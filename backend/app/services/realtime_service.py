"""Socket.IO real-time queue event hub with room scoping and deduplication."""

from __future__ import annotations

import logging
import uuid
from collections import deque
from datetime import datetime, timezone
from typing import Any, Dict, Set

import socketio

from app.config import get_settings
from app.models.domain import QueueEventType
from app.services.queue_service import queue_service
from app.utils.security import decode_patient_session_token

logger = logging.getLogger(__name__)


class RealtimeQueueService:
    """Manages Socket.IO connections, authorized room subscriptions, and event deduplication."""

    MAX_DEDUP_CACHE = 500

    def __init__(self) -> None:
        settings = get_settings()
        self.sio = socketio.AsyncServer(
            async_mode="asgi",
            cors_allowed_origins=settings.cors_origin_list or "*",
            logger=False,
            engineio_logger=False,
        )
        self._seen_event_ids: Set[str] = set()
        self._event_order: deque[str] = deque()
        self._sid_patient: Dict[str, str] = {}
        self._register_handlers()

    def _register_handlers(self) -> None:
        @self.sio.event
        async def connect(sid: str, environ: Dict[str, Any], auth: Dict[str, Any] | None = None) -> None:
            token = (auth or {}).get("access_token") if isinstance(auth, dict) else None
            if token:
                patient = decode_patient_session_token(str(token))
                if patient:
                    self._sid_patient[sid] = patient.patient_id
                    await self.sio.enter_room(sid, f"patient:{patient.patient_id}")
                    await self.sio.emit(
                        "connection_status",
                        {"status": "authenticated", "patient_id": patient.patient_id},
                        to=sid,
                    )
                    return
            await self.sio.emit("connection_status", {"status": "connected_guest"}, to=sid)

        @self.sio.event
        async def disconnect(sid: str) -> None:
            self._sid_patient.pop(sid, None)

        @self.sio.on("subscribe_token")
        async def subscribe_token(sid: str, data: Dict[str, Any]) -> Dict[str, Any]:
            token_id = str((data or {}).get("token_id", "")).strip().upper()
            access_token = (data or {}).get("access_token")
            patient_id = self._sid_patient.get(sid)

            if access_token and not patient_id:
                patient = decode_patient_session_token(str(access_token))
                if patient:
                    patient_id = patient.patient_id
                    self._sid_patient[sid] = patient_id
                    await self.sio.enter_room(sid, f"patient:{patient_id}")

            if not token_id or not patient_id:
                return {"ok": False, "error": "Authentication required to subscribe to live token updates."}

            lookup = await queue_service.get_authorized_token_status(
                requested_token_id=token_id,
                authenticated_patient_id=patient_id,
            )
            if lookup.summary is None:
                return {"ok": False, "error": lookup.reason or "Not authorized for this token."}

            await self.sio.enter_room(sid, f"token:{token_id}")
            return {"ok": True, "token_id": token_id}

        @self.sio.on("unsubscribe_token")
        async def unsubscribe_token(sid: str, data: Dict[str, Any]) -> Dict[str, Any]:
            token_id = str((data or {}).get("token_id", "")).strip().upper()
            if token_id:
                await self.sio.leave_room(sid, f"token:{token_id}")
            return {"ok": True}

    def _record_event_id(self, event_id: str) -> bool:
        """Return True if event_id is new; False if duplicate."""
        if event_id in self._seen_event_ids:
            return False
        self._seen_event_ids.add(event_id)
        self._event_order.append(event_id)
        while len(self._event_order) > self.MAX_DEDUP_CACHE:
            oldest = self._event_order.popleft()
            self._seen_event_ids.discard(oldest)
        return True

    async def emit_queue_event(
        self,
        *,
        event_type: QueueEventType,
        token_id: str,
        clinic_id: str = "clinic-main",
        event_id: str | None = None,
        queue_id: str | None = None,
        message: str | None = None,
        patients_ahead: int | None = None,
        estimated_wait_range: str | None = None,
        room: str | None = None,
        status: str | None = None,
    ) -> Dict[str, Any]:
        """Emit a deduplicated, room-scoped queue event to authorized subscribers."""
        eid = event_id or str(uuid.uuid4())
        if not self._record_event_id(eid):
            return {"emitted": False, "reason": "duplicate_event", "event_id": eid}

        clean_token = token_id.strip().upper()
        default_messages = {
            QueueEventType.TOKEN_CALLED: f"Your token {clean_token} has been called. Please proceed to {room or 'the consultation room'}.",
            QueueEventType.TOKEN_COMPLETED: f"Your consultation for token {clean_token} has been marked completed.",
            QueueEventType.TOKEN_SKIPPED: f"Your token {clean_token} was skipped. Please check in at the Registration Desk to have it recalled.",
            QueueEventType.TOKEN_CANCELLED: f"Your token {clean_token} has been cancelled. Please speak with reception if you need assistance.",
            QueueEventType.PRIORITY_UPDATED: f"Priority status has been updated for token {clean_token}.",
            QueueEventType.WAIT_TIME_UPDATED: f"Estimated waiting time updated for token {clean_token}: {estimated_wait_range or 'please check your live status'}.",
            QueueEventType.QUEUE_UPDATED: (
                f"Your queue position has changed. There are now {patients_ahead} patients ahead of you."
                if patients_ahead is not None
                else f"Queue status updated for token {clean_token}."
            ),
        }

        payload = {
            "event_id": eid,
            "event_type": event_type.value,
            "token_id": clean_token,
            "clinic_id": clinic_id,
            "queue_id": queue_id,
            "status": status,
            "room": room,
            "patients_ahead": patients_ahead,
            "estimated_wait_range": estimated_wait_range,
            "message": message or default_messages[event_type],
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

        # Scope strictly to subscribers verified for that token room
        await self.sio.emit(event_type.value, payload, room=f"token:{clean_token}")
        return {"emitted": True, "event_id": eid, "payload": payload}


realtime_service = RealtimeQueueService()
