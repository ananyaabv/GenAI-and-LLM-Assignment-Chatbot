"""Domain enums and structured dataclasses for Queue Cure AI."""

from enum import Enum


class ChatIntent(str, Enum):
    TOKEN_TRACKING = "token_tracking"
    QUEUE_POSITION = "queue_position"
    WAIT_TIME = "wait_time"
    QUEUE_DELAY = "queue_delay"
    CLINIC_INFO = "clinic_info"
    REGISTRATION = "registration"
    MISSED_TOKEN = "missed_token"
    PRIORITY_RULES = "priority_rules"
    WHEN_CALLED = "when_called"
    MEDICAL_EMERGENCY = "medical_emergency"
    MEDICAL_ADVICE = "medical_advice"
    GENERAL_ASSISTANCE = "general_assistance"


class TokenStatus(str, Enum):
    WAITING = "waiting"
    APPROACHING = "approaching"
    CALLED = "called"
    COMPLETED = "completed"
    SKIPPED = "skipped"
    CANCELLED = "cancelled"
    RECALLED = "recalled"


class QueueEventType(str, Enum):
    QUEUE_UPDATED = "queue_updated"
    TOKEN_CALLED = "token_called"
    TOKEN_COMPLETED = "token_completed"
    TOKEN_SKIPPED = "token_skipped"
    TOKEN_CANCELLED = "token_cancelled"
    PRIORITY_UPDATED = "priority_updated"
    WAIT_TIME_UPDATED = "wait_time_updated"


class DataStatus(str, Enum):
    VERIFIED = "verified"
    UNAVAILABLE = "unavailable"
    UNAUTHENTICATED = "unauthenticated"
    MULTIPLE_TOKENS = "multiple_tokens"
    NOT_FOUND = "not_found"
    ACCESS_DENIED = "access_denied"
    NOT_REQUIRED = "not_required"
