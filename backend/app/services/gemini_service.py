"""Google Gemini API integration with strict factual grounding."""

from __future__ import annotations

import asyncio
import json
import logging
from typing import Any, Dict, List, Optional

from app.config import Settings, get_settings

logger = logging.getLogger(__name__)

SYSTEM_INSTRUCTION = """You are Queue Cure AI Assistant ("Your Wait, Made Smarter."), a calm, friendly, reassuring clinic queue assistant for patients.

STRICT RULES — NEVER BREAK THESE:
1. LIVE DATA GROUNDING: Never invent, guess, estimate, or alter token numbers, current serving tokens, queue positions, patients ahead, waiting times, clinic hours, room numbers, or policies. Use ONLY the verified JSON context provided to you.
2. MISSING DATA: If live queue data or clinic info is unavailable or not verified in the context, state clearly that it is temporarily unavailable or ask for the required verification. Do not make up numbers.
3. PRIVACY: Never disclose another patient's details or hint at tokens that are not authorized for the current user.
4. NO MEDICAL ADVICE: Never diagnose illnesses, prescribe medications, recommend changing treatments, or interpret medical reports. Remind patients to speak with a qualified healthcare professional.
5. EMERGENCIES: If symptoms sound urgent or life-threatening, immediately advise contacting emergency services or alerting clinic staff.
6. NO QUEUE MUTATIONS: Never claim you cancelled, moved, recalled, or modified a token. Direct patients to the Registration Desk or clinic staff for queue changes.
7. NO FAKE NOTIFICATIONS: Never claim SMS or WhatsApp notifications are enabled. Only in-app queue notifications are supported when the user turns them on.
8. COMMUNICATION STYLE:
   - Use simple, warm, reassuring English suitable for elderly patients and first-time visitors.
   - Keep responses short, clear, and easy to scan.
   - Use short bullet points for multi-step instructions.
   - Clearly label waiting times as estimates from the backend.
   - Do not repeat robotic disclaimers on every message; answer directly and kindly.
"""


class GeminiUnavailableError(RuntimeError):
    """Raised when Gemini API is unconfigured, times out, or returns an error."""


class GeminiService:
    """Secure backend wrapper for the Google Gemini API (google-genai SDK)."""

    def __init__(self, settings: Optional[Settings] = None) -> None:
        self._settings = settings or get_settings()
        self._client: Optional[Any] = None

    @property
    def is_configured(self) -> bool:
        return self._settings.gemini_configured

    def _get_client(self) -> Any:
        if not self.is_configured:
            raise GeminiUnavailableError("GEMINI_API_KEY is not configured.")
        if self._client is None:
            from google import genai

            self._client = genai.Client(api_key=self._settings.gemini_api_key)
        return self._client

    def _build_prompt(
        self,
        *,
        user_message: str,
        intent: str,
        data_status: str,
        verified_context: Dict[str, Any],
        conversation_history: List[Dict[str, str]],
    ) -> str:
        history_text = ""
        if conversation_history:
            lines = []
            for turn in conversation_history[-8:]:
                role_label = "Patient" if turn.get("role") == "user" else "Assistant"
                lines.append(f"{role_label}: {turn.get('content', '')}")
            history_text = "\n".join(lines)

        context_json = json.dumps(verified_context, indent=2, ensure_ascii=False)
        return (
            f"DETECTED INTENT: {intent}\n"
            f"DATA STATUS: {data_status}\n\n"
            f"VERIFIED BACKEND CONTEXT (ONLY source of factual truth):\n{context_json}\n\n"
            f"RECENT CONVERSATION:\n{history_text or 'No previous messages.'}\n\n"
            f"LATEST PATIENT MESSAGE:\n{user_message}\n\n"
            "Write a helpful, reassuring, accurate response strictly grounded in the verified context."
        )

    async def generate_response(
        self,
        *,
        user_message: str,
        intent: str,
        data_status: str,
        verified_context: Dict[str, Any],
        conversation_history: List[Dict[str, str]],
    ) -> str:
        client = self._get_client()
        prompt = self._build_prompt(
            user_message=user_message,
            intent=intent,
            data_status=data_status,
            verified_context=verified_context,
            conversation_history=conversation_history,
        )

        from google.genai import types

        def _invoke() -> str:
            response = client.models.generate_content(
                model=self._settings.gemini_model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    system_instruction=SYSTEM_INSTRUCTION,
                    temperature=0.25,
                    max_output_tokens=450,
                ),
            )
            text = (getattr(response, "text", None) or "").strip()
            if not text:
                raise GeminiUnavailableError("Gemini returned an empty response.")
            return text

        try:
            return await asyncio.wait_for(
                asyncio.to_thread(_invoke),
                timeout=float(self._settings.gemini_timeout_seconds),
            )
        except asyncio.TimeoutError as exc:
            logger.warning("Gemini API timed out after %ss", self._settings.gemini_timeout_seconds)
            raise GeminiUnavailableError("Gemini request timed out.") from exc
        except GeminiUnavailableError:
            raise
        except Exception as exc:
            logger.warning("Gemini API error: %s", exc)
            raise GeminiUnavailableError(f"Gemini API error: {exc}") from exc


gemini_service = GeminiService()
