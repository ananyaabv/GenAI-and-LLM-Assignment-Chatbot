"""Live queue, token verification, and clinic knowledge base retrieval service."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import httpx

from app.config import Settings, get_settings
from app.database import DatabaseManager, db_manager
from app.models.domain import DataStatus
from app.schemas.chat import QueueDataSummary
from app.utils.security import constant_time_equals

logger = logging.getLogger(__name__)


@dataclass
class TokenLookupResult:
    data_status: DataStatus
    summary: Optional[QueueDataSummary] = None
    available_tokens: Optional[List[Dict[str, str]]] = None
    patient_id: Optional[str] = None
    reason: Optional[str] = None


class QueueService:
    """Retrieves verified live queue data and clinic info with strict privacy enforcement."""

    ACTIVE_STATUSES = {"waiting", "approaching", "called", "recalled"}

    def __init__(
        self,
        db_mgr: DatabaseManager = db_manager,
        settings: Optional[Settings] = None,
    ) -> None:
        self._db_mgr = db_mgr
        self._settings = settings or get_settings()

    def _source_mode(self) -> str:
        return self._settings.queue_data_source.strip().lower()

    def _format_wait_range(self, minutes: int) -> str:
        if minutes <= 0:
            return "Ready now"
        if minutes <= 5:
            return "Under 5 minutes"
        low = max(5, (minutes // 5) * 5)
        high = low + 10
        return f"approximately {low}–{high} minutes"

    async def get_clinic_info(self, clinic_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
        target_id = clinic_id or self._settings.default_clinic_id
        if self._source_mode() == "unavailable":
            return None
        if not self._db_mgr.is_connected:
            return None
        clinic = await self._db_mgr.db["clinics"].find_one({"clinic_id": target_id}, {"_id": 0})
        return clinic

    async def verify_token_credentials(
        self,
        token_id: str,
        verification_code: str,
    ) -> Optional[Dict[str, Any]]:
        """Verify token ID + last 4 digits of registered phone number."""
        if not self._db_mgr.is_connected or self._source_mode() == "unavailable":
            return None
        token_doc = await self._db_mgr.db["tokens"].find_one({"token_id": token_id.upper()}, {"_id": 0})
        if not token_doc:
            return None
        expected_code = str(token_doc.get("verification_code", ""))
        if not constant_time_equals(expected_code, verification_code.strip()):
            return None

        patient_id = token_doc["patient_id"]
        patient = await self._db_mgr.db["patients"].find_one({"patient_id": patient_id}, {"_id": 0})
        active_tokens = await self.get_patient_active_tokens(patient_id)
        return {
            "patient_id": patient_id,
            "display_name": patient.get("display_name", "Patient") if patient else "Patient",
            "verified_token_ids": [t["token_id"] for t in active_tokens] or [token_doc["token_id"]],
        }

    async def get_patient_active_tokens(self, patient_id: str) -> List[Dict[str, Any]]:
        if not self._db_mgr.is_connected:
            return []
        cursor = self._db_mgr.db["tokens"].find(
            {
                "patient_id": patient_id,
                "status": {"$in": list(self.ACTIVE_STATUSES)},
            },
            {"_id": 0, "verification_code": 0},
        )
        return await cursor.to_list(length=20)

    async def _fetch_external_token(self, token_id: str) -> Optional[Dict[str, Any]]:
        if not self._settings.external_queue_api_url:
            return None
        headers = {}
        if self._settings.external_queue_api_key:
            headers["Authorization"] = f"Bearer {self._settings.external_queue_api_key}"
        url = f"{self._settings.external_queue_api_url.rstrip('/')}/tokens/{token_id.upper()}"
        async with httpx.AsyncClient(timeout=8.0) as client:
            resp = await client.get(url, headers=headers)
            if resp.status_code == 404:
                return {"_not_found": True}
            resp.raise_for_status()
            return resp.json()

    def _compute_summary(
        self,
        token_doc: Dict[str, Any],
        queue_doc: Optional[Dict[str, Any]],
        clinic_doc: Optional[Dict[str, Any]],
    ) -> QueueDataSummary:
        status = str(token_doc.get("status", "waiting"))
        token_id = str(token_doc["token_id"])
        current_serving = queue_doc.get("current_token_id") if queue_doc else None
        is_delayed = bool(queue_doc.get("is_delayed", False)) if queue_doc else False
        delay_reason = queue_doc.get("delay_reason") if queue_doc else None
        room = str(token_doc.get("room") or (queue_doc.get("room") if queue_doc else "Reception will advise"))
        department = str(token_doc.get("department") or (queue_doc.get("department") if queue_doc else "General"))

        patients_ahead: Optional[int] = None
        est_minutes: Optional[int] = None
        est_range: Optional[str] = None

        if status in {"completed", "cancelled", "skipped"}:
            patients_ahead = None
            est_minutes = None
            est_range = None
        elif status == "called":
            patients_ahead = 0
            est_minutes = 0
            est_range = "Ready now"
        elif queue_doc:
            order: List[str] = list(queue_doc.get("active_token_order", []))
            avg_mins = int(queue_doc.get("avg_consultation_minutes", 8))
            if token_id in order:
                token_idx = order.index(token_id)
                current_idx = order.index(current_serving) if current_serving in order else 0
                patients_ahead = max(0, token_idx - current_idx)
                delay_buffer = 5 if is_delayed and patients_ahead > 0 else 0
                est_minutes = max(0, patients_ahead * avg_mins + delay_buffer)
                est_range = self._format_wait_range(est_minutes)

        return QueueDataSummary(
            token_id=token_id,
            clinic_id=str(token_doc.get("clinic_id", self._settings.default_clinic_id)),
            clinic_name=clinic_doc.get("name") if clinic_doc else None,
            department=department,
            room=room,
            status=status,
            priority=str(token_doc.get("priority", "standard")),
            current_serving_token=current_serving,
            patients_ahead=patients_ahead,
            estimated_wait_minutes=est_minutes,
            estimated_wait_range=est_range,
            is_delayed=is_delayed,
            delay_reason=delay_reason,
            updated_at=str(
                (queue_doc.get("updated_at") if queue_doc else None)
                or token_doc.get("updated_at")
                or datetime.now(timezone.utc).isoformat()
            ),
        )

    async def get_authorized_token_status(
        self,
        *,
        requested_token_id: Optional[str] = None,
        authenticated_patient_id: Optional[str] = None,
        verification_code: Optional[str] = None,
    ) -> TokenLookupResult:
        """Look up live token status while strictly enforcing patient identity and availability."""
        source_mode = self._source_mode()
        if source_mode == "unavailable":
            return TokenLookupResult(
                data_status=DataStatus.UNAVAILABLE,
                reason="Live queue source is explicitly unavailable.",
            )

        if source_mode == "external_api":
            if not requested_token_id:
                return TokenLookupResult(
                    data_status=DataStatus.UNAUTHENTICATED,
                    reason="Please provide your token number and verification code.",
                )
            try:
                ext_data = await self._fetch_external_token(requested_token_id)
            except Exception as exc:
                logger.warning("External queue API error: %s", exc)
                return TokenLookupResult(
                    data_status=DataStatus.UNAVAILABLE,
                    reason="Unable to reach the live queue service.",
                )
            if not ext_data or ext_data.get("_not_found"):
                return TokenLookupResult(
                    data_status=DataStatus.NOT_FOUND,
                    reason="Token not found.",
                )
            owner_id = ext_data.get("patient_id")
            if authenticated_patient_id:
                if owner_id != authenticated_patient_id:
                    return TokenLookupResult(
                        data_status=DataStatus.ACCESS_DENIED,
                        reason="You do not have permission to view another patient's token.",
                    )
            elif not (verification_code and constant_time_equals(str(ext_data.get("verification_code", "")), verification_code)):
                return TokenLookupResult(
                    data_status=DataStatus.UNAUTHENTICATED,
                    reason="Verification required to view this token.",
                )
            summary = self._compute_summary(ext_data, ext_data.get("queue"), ext_data.get("clinic"))
            return TokenLookupResult(data_status=DataStatus.VERIFIED, summary=summary, patient_id=owner_id)

        # Default: MongoDB source
        if not self._db_mgr.is_connected:
            return TokenLookupResult(
                data_status=DataStatus.UNAVAILABLE,
                reason="Live queue database is temporarily unavailable.",
            )

        # Case 1: Specific token requested
        if requested_token_id:
            token_doc = await self._db_mgr.db["tokens"].find_one(
                {"token_id": requested_token_id.upper()},
                {"_id": 0},
            )
            if not token_doc:
                # Avoid revealing whether unverified tokens belong to someone else vs invalid
                if not authenticated_patient_id and not verification_code:
                    return TokenLookupResult(
                        data_status=DataStatus.UNAUTHENTICATED,
                        reason="Please verify your identity with your token number and the last 4 digits of your registered phone number.",
                    )
                return TokenLookupResult(
                    data_status=DataStatus.NOT_FOUND,
                    reason=f"We could not find token {requested_token_id.upper()}.",
                )

            owner_id = token_doc.get("patient_id")
            authorized = False
            if authenticated_patient_id:
                if owner_id == authenticated_patient_id:
                    authorized = True
                else:
                    return TokenLookupResult(
                        data_status=DataStatus.ACCESS_DENIED,
                        reason="For patient privacy, I cannot share another patient's token details.",
                    )
            elif verification_code:
                if constant_time_equals(str(token_doc.get("verification_code", "")), verification_code):
                    authorized = True
                else:
                    return TokenLookupResult(
                        data_status=DataStatus.ACCESS_DENIED,
                        reason="The verification details did not match that token.",
                    )

            if not authorized:
                return TokenLookupResult(
                    data_status=DataStatus.UNAUTHENTICATED,
                    reason="Please verify your access before I share live status for that token.",
                )

            queue_doc = await self._db_mgr.db["queues"].find_one({"queue_id": token_doc.get("queue_id")}, {"_id": 0})
            clinic_doc = await self._db_mgr.db["clinics"].find_one({"clinic_id": token_doc.get("clinic_id")}, {"_id": 0})
            summary = self._compute_summary(token_doc, queue_doc, clinic_doc)
            return TokenLookupResult(data_status=DataStatus.VERIFIED, summary=summary, patient_id=owner_id)

        # Case 2: No specific token requested; use authenticated patient's active tokens
        if not authenticated_patient_id:
            return TokenLookupResult(
                data_status=DataStatus.UNAUTHENTICATED,
                reason="Please share your token number and the last 4 digits of your registered phone number (or verify your token above) so I can check your live queue status.",
            )

        active_tokens = await self.get_patient_active_tokens(authenticated_patient_id)
        if not active_tokens:
            return TokenLookupResult(
                data_status=DataStatus.NOT_FOUND,
                reason="No active queue tokens were found for your account right now.",
            )

        if len(active_tokens) > 1:
            options = [
                {
                    "token_id": t["token_id"],
                    "department": t.get("department", "General"),
                    "status": t.get("status", "waiting"),
                    "room": t.get("room", ""),
                }
                for t in active_tokens
            ]
            return TokenLookupResult(
                data_status=DataStatus.MULTIPLE_TOKENS,
                available_tokens=options,
                patient_id=authenticated_patient_id,
                reason="You have more than one active token. Please choose which one you'd like to check.",
            )

        only_token = active_tokens[0]
        queue_doc = await self._db_mgr.db["queues"].find_one({"queue_id": only_token.get("queue_id")}, {"_id": 0})
        clinic_doc = await self._db_mgr.db["clinics"].find_one({"clinic_id": only_token.get("clinic_id")}, {"_id": 0})
        summary = self._compute_summary(only_token, queue_doc, clinic_doc)
        return TokenLookupResult(data_status=DataStatus.VERIFIED, summary=summary, patient_id=authenticated_patient_id)


queue_service = QueueService()
