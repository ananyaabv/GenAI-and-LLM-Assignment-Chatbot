"""Request/response schemas for chatbot, verification, clinic info, and events."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field, field_validator

from app.models.domain import ChatIntent, DataStatus, QueueEventType


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000, description="Patient's natural-language message.")
    conversation_id: Optional[str] = Field(default=None, max_length=120)
    patient_id: Optional[str] = Field(default=None, max_length=120)
    token_id: Optional[str] = Field(default=None, max_length=64)
    clinic_id: Optional[str] = Field(default=None, max_length=64)
    verification_code: Optional[str] = Field(default=None, max_length=16)

    @field_validator("message")
    @classmethod
    def strip_and_check_message(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Message cannot be empty or whitespace.")
        return cleaned

    @field_validator("token_id")
    @classmethod
    def normalize_token_id(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = value.strip().upper()
        return cleaned or None


class QueueDataSummary(BaseModel):
    token_id: str
    clinic_id: str
    clinic_name: Optional[str] = None
    department: str
    room: str
    status: str
    priority: str
    current_serving_token: Optional[str] = None
    patients_ahead: Optional[int] = None
    estimated_wait_minutes: Optional[int] = None
    estimated_wait_range: Optional[str] = None
    is_delayed: bool = False
    delay_reason: Optional[str] = None
    updated_at: str


class ChatResponse(BaseModel):
    response: str
    conversation_id: str
    intent: ChatIntent
    data_status: DataStatus
    queue_data: Optional[QueueDataSummary] = None
    available_tokens: Optional[List[Dict[str, str]]] = None
    sources: List[str] = Field(default_factory=list)
    suggestions: List[str] = Field(default_factory=list)
    ai_provider: str = "gemini"
    timestamp: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class TokenVerifyRequest(BaseModel):
    token_id: str = Field(..., min_length=2, max_length=64)
    verification_code: str = Field(..., min_length=4, max_length=16, description="Last 4 digits of registered phone number.")

    @field_validator("token_id")
    @classmethod
    def upper_token(cls, value: str) -> str:
        return value.strip().upper()

    @field_validator("verification_code")
    @classmethod
    def clean_code(cls, value: str) -> str:
        return value.strip()


class TokenVerifyResponse(BaseModel):
    access_token: str
    patient_id: str
    display_name: str
    verified_token_ids: List[str]
    expires_in_minutes: int


class MessageRecord(BaseModel):
    message_id: str
    role: str
    content: str
    intent: Optional[str] = None
    data_status: Optional[str] = None
    queue_data: Optional[Dict[str, Any]] = None
    sources: List[str] = Field(default_factory=list)
    suggestions: List[str] = Field(default_factory=list)
    ai_provider: Optional[str] = None
    timestamp: str


class ConversationSummary(BaseModel):
    conversation_id: str
    title: str
    last_message_preview: str
    message_count: int
    active_token_id: Optional[str] = None
    updated_at: str


class ConversationHistoryResponse(BaseModel):
    conversation_id: str
    title: str
    active_token_id: Optional[str] = None
    messages: List[MessageRecord]
    updated_at: str


class QueueEventEmitRequest(BaseModel):
    event_id: Optional[str] = Field(default=None, max_length=120)
    event_type: QueueEventType
    token_id: str = Field(..., min_length=2, max_length=64)
    clinic_id: str = Field(default="clinic-main", max_length=64)
    queue_id: Optional[str] = Field(default=None, max_length=64)
    message: Optional[str] = Field(default=None, max_length=500)
    patients_ahead: Optional[int] = Field(default=None, ge=0)
    estimated_wait_range: Optional[str] = Field(default=None, max_length=64)
    room: Optional[str] = Field(default=None, max_length=64)
    status: Optional[str] = Field(default=None, max_length=32)


class HealthResponse(BaseModel):
    status: str
    service: str
    database: str
    gemini: str
    queue_data_source: str
    socketio: str
    timestamp: str
