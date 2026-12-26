"""Chatbot conversation, history, verification, health, and realtime event routes."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, Header, HTTPException, status

from app.config import get_settings
from app.database import db_manager
from app.schemas.chat import (
    ChatRequest,
    ChatResponse,
    ConversationHistoryResponse,
    ConversationSummary,
    HealthResponse,
    MessageRecord,
    QueueEventEmitRequest,
    TokenVerifyRequest,
    TokenVerifyResponse,
)
from app.services.chatbot_service import chatbot_service
from app.services.context_service import context_service
from app.services.gemini_service import gemini_service
from app.services.queue_service import queue_service
from app.services.realtime_service import realtime_service
from app.utils.security import (
    AuthenticatedPatient,
    constant_time_equals,
    create_patient_session_token,
    extract_optional_patient,
)

router = APIRouter(prefix="/api/chat", tags=["Chatbot"])


@router.post("", response_model=ChatResponse)
async def send_chat_message(
    payload: ChatRequest,
    auth_patient: Optional[AuthenticatedPatient] = Depends(extract_optional_patient),
) -> ChatResponse:
    """Process a patient's message through intent detection, backend verification, and Gemini."""
    return await chatbot_service.process_message(payload, auth_patient=auth_patient)


@router.post("/verify-token", response_model=TokenVerifyResponse)
async def verify_token(payload: TokenVerifyRequest) -> TokenVerifyResponse:
    """Verify a patient's token ID + phone last 4 digits and issue a scoped JWT session."""
    if not db_manager.is_connected:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Live queue verification is temporarily unavailable because the database is offline.",
        )

    verified = await queue_service.verify_token_credentials(
        token_id=payload.token_id,
        verification_code=payload.verification_code,
    )
    if not verified:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="We couldn't verify that token number and phone code. Please check both details or visit the Registration Desk.",
        )

    access_token, expires_minutes = create_patient_session_token(
        patient_id=verified["patient_id"],
        display_name=verified["display_name"],
        token_id=payload.token_id,
    )
    return TokenVerifyResponse(
        access_token=access_token,
        patient_id=verified["patient_id"],
        display_name=verified["display_name"],
        verified_token_ids=verified["verified_token_ids"],
        expires_in_minutes=expires_minutes,
    )


@router.get("/conversations", response_model=List[ConversationSummary])
async def list_conversations(
    auth_patient: Optional[AuthenticatedPatient] = Depends(extract_optional_patient),
) -> List[ConversationSummary]:
    """List saved conversations visible to the current user."""
    if not db_manager.is_connected:
        return []
    docs = await context_service.list_conversations(
        patient_id=auth_patient.patient_id if auth_patient else None
    )
    return [
        ConversationSummary(
            conversation_id=d["conversation_id"],
            title=d.get("title", "Clinic Conversation"),
            last_message_preview=d.get("last_message_preview", ""),
            message_count=int(d.get("message_count", 0)),
            active_token_id=d.get("active_token_id"),
            updated_at=d.get("updated_at", datetime.now(timezone.utc).isoformat()),
        )
        for d in docs
    ]


@router.get("/history/{conversation_id}", response_model=ConversationHistoryResponse)
async def get_chat_history(
    conversation_id: str,
    auth_patient: Optional[AuthenticatedPatient] = Depends(extract_optional_patient),
) -> ConversationHistoryResponse:
    """Retrieve message history for a specific conversation with ownership enforcement."""
    if not db_manager.is_connected:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Conversation history is temporarily unavailable because the database is offline.",
        )
    meta = await context_service.get_conversation_meta(conversation_id)
    if not meta:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")

    owner = meta.get("patient_id")
    if owner and (not auth_patient or auth_patient.patient_id != owner):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to view this conversation.",
        )

    raw_messages = await context_service.get_messages(conversation_id)
    return ConversationHistoryResponse(
        conversation_id=conversation_id,
        title=meta.get("title", "Clinic Conversation"),
        active_token_id=meta.get("active_token_id"),
        messages=[MessageRecord(**m) for m in raw_messages],
        updated_at=meta.get("updated_at", datetime.now(timezone.utc).isoformat()),
    )


@router.delete("/history/{conversation_id}")
async def delete_chat_history(
    conversation_id: str,
    auth_patient: Optional[AuthenticatedPatient] = Depends(extract_optional_patient),
) -> dict:
    """Delete a conversation and its messages with ownership enforcement."""
    if not db_manager.is_connected:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Conversation history is temporarily unavailable because the database is offline.",
        )
    try:
        deleted = await context_service.delete_conversation(
            conversation_id=conversation_id,
            patient_id=auth_patient.patient_id if auth_patient else None,
        )
    except PermissionError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc

    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")
    return {"deleted": True, "conversation_id": conversation_id}


@router.post("/queue-events/emit")
async def emit_internal_queue_event(
    payload: QueueEventEmitRequest,
    x_internal_api_key: Optional[str] = Header(default=None),
) -> dict:
    """Internal webhook for upstream clinic queue systems to broadcast verified real-time events."""
    settings = get_settings()
    if not settings.internal_api_key or not constant_time_equals(
        settings.internal_api_key, x_internal_api_key or ""
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Valid X-Internal-Api-Key header required.",
        )
    return await realtime_service.emit_queue_event(
        event_id=payload.event_id,
        event_type=payload.event_type,
        token_id=payload.token_id,
        clinic_id=payload.clinic_id,
        queue_id=payload.queue_id,
        message=payload.message,
        patients_ahead=payload.patients_ahead,
        estimated_wait_range=payload.estimated_wait_range,
        room=payload.room,
        status=payload.status,
    )


@router.get("/health", response_model=HealthResponse)
async def health_check() -> HealthResponse:
    """Report live status of backend, database, Gemini configuration, queue source, and Socket.IO."""
    settings = get_settings()
    db_status = db_manager.status
    gemini_status = "configured" if gemini_service.is_configured else "unconfigured"
    overall = "ok" if db_manager.is_connected and gemini_service.is_configured else "degraded"
    return HealthResponse(
        status=overall,
        service="Queue Cure AI Assistant Backend",
        database=db_status,
        gemini=gemini_status,
        queue_data_source=settings.queue_data_source,
        socketio="ready",
        timestamp=datetime.now(timezone.utc).isoformat(),
    )
