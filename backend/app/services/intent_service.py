"""Intent recognition with conversation follow-up awareness."""

from __future__ import annotations

import re
from typing import Optional

from app.models.domain import ChatIntent
from app.utils.safety import is_medical_advice_request, is_medical_emergency

FOLLOW_UP_WAIT_PATTERNS = [
    r"\bhow long will (that|it) take\b",
    r"\bhow long (for|until) that\b",
    r"\bwhat about (the )?wait\b",
]

FOLLOW_UP_REFRESH_PATTERNS = [
    r"^(and )?what about now\??$",
    r"^any update(s)?\??$",
    r"^update( me)?\??$",
    r"^still the same\??$",
    r"^how about now\??$",
    r"^and now\??$",
    r"^is it closer\??$",
]


class IntentService:
    """Identifies patient intent from natural language and prior conversation context."""

    QUEUE_INTENTS = {
        ChatIntent.TOKEN_TRACKING,
        ChatIntent.QUEUE_POSITION,
        ChatIntent.WAIT_TIME,
        ChatIntent.QUEUE_DELAY,
        ChatIntent.WHEN_CALLED,
    }

    def detect_intent(
        self,
        message: str,
        last_intent: Optional[str] = None,
        has_active_token: bool = False,
    ) -> ChatIntent:
        text = message.lower().strip()

        # 1. Safety-first priority checks
        if is_medical_emergency(text):
            return ChatIntent.MEDICAL_EMERGENCY

        if is_medical_advice_request(text):
            return ChatIntent.MEDICAL_ADVICE

        # 2. Context-aware follow-up resolution
        if any(re.search(pattern, text) for pattern in FOLLOW_UP_WAIT_PATTERNS):
            return ChatIntent.WAIT_TIME

        if any(re.search(pattern, text) for pattern in FOLLOW_UP_REFRESH_PATTERNS):
            if last_intent == ChatIntent.WAIT_TIME.value:
                return ChatIntent.WAIT_TIME
            if last_intent in {ChatIntent.QUEUE_POSITION.value, ChatIntent.TOKEN_TRACKING.value}:
                return ChatIntent.QUEUE_POSITION
            if has_active_token:
                return ChatIntent.TOKEN_TRACKING

        # 3. Direct domain intents
        if any(
            phrase in text
            for phrase in [
                "missed my turn",
                "missed token",
                "skipped",
                "miss my turn",
                "called and i missed",
                "what if i miss",
                "recalled",
                "recall my token",
                "cancelled token",
                "canceled token",
            ]
        ):
            return ChatIntent.MISSED_TOKEN

        if any(
            phrase in text
            for phrase in [
                "priority",
                "senior citizen",
                "elderly",
                "pregnant",
                "emergency queue",
                "wheelchair priority",
                "how does the queue work",
                "how queue works",
            ]
        ):
            return ChatIntent.PRIORITY_RULES

        if any(
            phrase in text
            for phrase in [
                "when my turn arrives",
                "when my token is called",
                "what should i do when called",
                "where is the consultation room",
                "which room",
            ]
        ) and not any(w in text for w in ["department", "pharmacy", "lab location"]):
            return ChatIntent.WHEN_CALLED

        if any(
            phrase in text
            for phrase in [
                "register",
                "registration",
                "documents",
                "what to bring",
                "what should i bring",
                "id proof",
                "photo id",
                "first visit",
                "check in",
                "check-in",
            ]
        ):
            return ChatIntent.REGISTRATION

        if any(
            phrase in text
            for phrase in [
                "open",
                "close",
                "closing",
                "opening",
                "hours",
                "timings",
                "timing",
                "location",
                "address",
                "department",
                "facility",
                "facilities",
                "wifi",
                "wi-fi",
                "parking",
                "wheelchair",
                "water",
                "policy",
                "policies",
                "phone number",
                "contact",
                "saturday",
                "sunday",
            ]
        ):
            return ChatIntent.CLINIC_INFO

        if any(phrase in text for phrase in ["delay", "delayed", "taking so long", "moving slow", "why slow"]):
            return ChatIntent.QUEUE_DELAY

        if any(
            phrase in text
            for phrase in [
                "how long",
                "wait time",
                "waiting time",
                "estimated time",
                "minutes left",
                "until my turn",
                "when will i be seen",
                "eta",
            ]
        ):
            return ChatIntent.WAIT_TIME

        if any(
            phrase in text
            for phrase in [
                "how many people",
                "how many patients",
                "ahead of me",
                "before me",
                "queue position",
                "my position",
                "currently being served",
                "serving now",
                "serving token",
                "turn approaching",
                "turn close",
            ]
        ):
            return ChatIntent.QUEUE_POSITION

        if any(
            phrase in text
            for phrase in [
                "my token",
                "where is my token",
                "track",
                "token status",
                "token number",
                "has my token",
                "been called",
                "check token",
                "live queue",
            ]
        ):
            return ChatIntent.TOKEN_TRACKING

        # Token ID mentioned directly (e.g. "GM-018")
        if re.search(r"\b[a-z]{2,4}-\d{2,5}\b", text):
            return ChatIntent.TOKEN_TRACKING

        # Contextual room follow-up
        if has_active_token and any(w in text for w in ["room", "doctor", "turn", "status", "close"]):
            return ChatIntent.TOKEN_TRACKING

        return ChatIntent.GENERAL_ASSISTANCE

    def requires_live_queue_data(self, intent: ChatIntent) -> bool:
        return intent in self.QUEUE_INTENTS

    def requires_clinic_info(self, intent: ChatIntent) -> bool:
        return intent in {
            ChatIntent.CLINIC_INFO,
            ChatIntent.REGISTRATION,
            ChatIntent.MISSED_TOKEN,
            ChatIntent.PRIORITY_RULES,
            ChatIntent.WHEN_CALLED,
            ChatIntent.GENERAL_ASSISTANCE,
        }


intent_service = IntentService()
