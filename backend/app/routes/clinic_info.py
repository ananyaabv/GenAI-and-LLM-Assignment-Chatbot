"""Verified clinic information API route."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, status

from app.services.queue_service import queue_service

router = APIRouter(prefix="/api/chat", tags=["Clinic Info"])


@router.get("/clinic-info/{clinic_id}")
async def get_clinic_info(clinic_id: str) -> dict:
    """Return verified operating hours, departments, documents, and policies for a clinic."""
    clinic = await queue_service.get_clinic_info(clinic_id)
    if not clinic:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Verified clinic information is unavailable right now.",
        )
    return {
        "clinic": clinic,
        "source": f"Clinic Knowledge Base ({clinic.get('name', clinic_id)})",
    }
