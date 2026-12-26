"""Live token status API route with strict patient privacy verification."""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.models.domain import DataStatus
from app.services.queue_service import queue_service
from app.utils.security import AuthenticatedPatient, extract_optional_patient

router = APIRouter(prefix="/api/chat", tags=["Queue Context"])


@router.get("/token-status/{token_id}")
async def get_token_status(
    token_id: str,
    verification_code: Optional[str] = Query(default=None, min_length=4, max_length=16),
    auth_patient: Optional[AuthenticatedPatient] = Depends(extract_optional_patient),
) -> dict:
    """Retrieve live status for a single token after verifying identity."""
    result = await queue_service.get_authorized_token_status(
        requested_token_id=token_id.upper(),
        authenticated_patient_id=auth_patient.patient_id if auth_patient else None,
        verification_code=verification_code,
    )

    if result.data_status == DataStatus.UNAVAILABLE:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=result.reason or "Live queue status is temporarily unavailable.",
        )
    if result.data_status == DataStatus.UNAUTHENTICATED:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=result.reason or "Authentication or token verification required.",
        )
    if result.data_status == DataStatus.ACCESS_DENIED:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=result.reason or "You are not authorized to access this token.",
        )
    if result.data_status == DataStatus.NOT_FOUND or result.summary is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=result.reason or "Token not found.",
        )

    return {
        "data_status": result.data_status.value,
        "queue_data": result.summary.model_dump(),
        "source": "Live Clinic Queue Service",
    }
