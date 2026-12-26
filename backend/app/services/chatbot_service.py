"""Orchestrates the full Queue Cure AI chatbot workflow."""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from app.models.domain import ChatIntent, DataStatus
from app.schemas.chat import ChatRequest, ChatResponse, QueueDataSummary
from app.services.context_service import ContextService, context_service
from app.services.gemini_service import GeminiService, GeminiUnavailableError, gemini_service
from app.services.intent_service import IntentService, intent_service
from app.services.queue_service import QueueService, TokenLookupResult, queue_service
from app.utils.safety import (
    extract_token_id_from_text,
    is_prompt_injection_or_unauthorized_action,
)
from app.utils.security import AuthenticatedPatient

logger = logging.getLogger(__name__)


class ChatbotService:
    """Executes the grounded 8-step patient chatbot pipeline."""

    def __init__(
        self,
        intents: IntentService = intent_service,
        contexts: ContextService = context_service,
        queues: QueueService = queue_service,
        llm: GeminiService = gemini_service,
    ) -> None:
        self._intents = intents
        self._contexts = contexts
        self._queues = queues
        self._llm = llm

    def _build_suggestions(
        self,
        intent: ChatIntent,
        data_status: DataStatus,
        summary: Optional[QueueDataSummary] = None,
    ) -> List[str]:
        if intent == ChatIntent.MEDICAL_EMERGENCY:
            return ["Where is the Registration Desk?", "Clinic contact number"]
        if data_status == DataStatus.UNAUTHENTICATED:
            return ["Clinic timings", "Registration help", "Missed token policy"]
        if data_status == DataStatus.UNAVAILABLE:
            return ["Clinic timings", "What documents should I bring?", "Missed token policy"]
        if data_status == DataStatus.ACCESS_DENIED:
            return ["Check my own token", "Missed token policy", "Clinic timings"]
        if summary and summary.status == "called":
            return ["What should I do when my turn arrives?", "Clinic department locations"]
        if summary and summary.is_delayed:
            return ["Why is there a delay?", "Notify me when my turn is close", "What if I miss my turn?"]
        if intent in {ChatIntent.TOKEN_TRACKING, ChatIntent.QUEUE_POSITION, ChatIntent.WAIT_TIME}:
            return ["Why is there a delay?", "How long until my turn?", "Where is the consultation room?"]
        if intent == ChatIntent.MISSED_TOKEN:
            return ["Track my token", "Where is the Registration Desk?", "How does priority work?"]
        if intent in {ChatIntent.CLINIC_INFO, ChatIntent.REGISTRATION}:
            return ["Track my token", "How long is my wait?", "How does priority work?"]
        return ["Track my token", "Check waiting time", "Clinic timings"]

    def _verified_fallback_response(
        self,
        *,
        intent: ChatIntent,
        data_status: DataStatus,
        lookup: Optional[TokenLookupResult],
        clinic_info: Optional[Dict[str, Any]],
        ai_unavailable_note: bool = False,
    ) -> str:
        """Transparent fallback strictly presenting verified backend data (never invented)."""
        note = (
            "\n\n*(Note: Live AI phrasing is temporarily unavailable because the Gemini API is not connected, "
            "so I'm sharing your verified clinic information directly.)*"
            if ai_unavailable_note
            else ""
        )

        if data_status == DataStatus.UNAVAILABLE:
            if intent in {
                ChatIntent.CLINIC_INFO,
                ChatIntent.REGISTRATION,
                ChatIntent.MISSED_TOKEN,
                ChatIntent.PRIORITY_RULES,
                ChatIntent.WHEN_CALLED,
            }:
                return (
                    "I'm unable to retrieve verified clinic information right now. "
                    "Please try again shortly or contact the clinic reception for assistance."
                )
            return (
                "I'm unable to retrieve your live queue status right now. "
                "Please try again shortly or contact the clinic reception for the latest update."
            )

        if data_status == DataStatus.ACCESS_DENIED:
            return (
                "For patient privacy, I cannot share another patient's token details. "
                "Please use your own verified token number or ask the Registration Desk for help."
            )

        if data_status == DataStatus.UNAUTHENTICATED:
            return (
                "To protect your privacy, I need to verify your token first. "
                "Please click **Verify Token** or share your token number along with the last 4 digits of your registered phone number."
            )

        if data_status == DataStatus.MULTIPLE_TOKENS and lookup and lookup.available_tokens:
            bullets = "\n".join(
                f"- **{t['token_id']}** ({t['department']} — {t['status'].title()})"
                for t in lookup.available_tokens
            )
            return (
                "You currently have more than one active token:\n\n"
                f"{bullets}\n\n"
                "Which token would you like me to check?"
            )

        if data_status == DataStatus.NOT_FOUND:
            return (
                (lookup.reason if lookup and lookup.reason else None)
                or "I couldn't find an active token matching that request. Please double-check your token number or visit the Registration Desk."
            )

        if data_status == DataStatus.VERIFIED and lookup and lookup.summary:
            s = lookup.summary
            lines = [f"Here is the latest verified status for token **{s.token_id}** ({s.department}):"]
            lines.append(f"- **Status:** {s.status.replace('_', ' ').title()}")
            if s.current_serving_token:
                lines.append(f"- **Currently serving:** {s.current_serving_token}")
            if s.patients_ahead is not None:
                people_label = "patient" if s.patients_ahead == 1 else "patients"
                lines.append(f"- **Patients ahead:** {s.patients_ahead} {people_label}")
            if s.estimated_wait_range:
                lines.append(f"- **Estimated wait:** {s.estimated_wait_range} (estimate from live queue)")
            lines.append(f"- **Consultation room:** {s.room}")
            if s.is_delayed:
                reason = s.delay_reason or "Clinic staff have reported a temporary delay."
                lines.append(f"- **Delay alert:** {reason}")
            return "\n".join(lines) + note

        if clinic_info:
            if intent == ChatIntent.MISSED_TOKEN:
                return f"**Missed Token Policy:**\n{clinic_info.get('policies', {}).get('missed_token', '')}{note}"
            if intent == ChatIntent.PRIORITY_RULES:
                policies = clinic_info.get("policies", {})
                return (
                    f"**Priority Handling:**\n{policies.get('priority_handling', '')}\n\n"
                    f"- **Senior Citizens:** {policies.get('senior_priority', '')}\n"
                    f"- **Emergencies:** {policies.get('emergency_priority', '')}{note}"
                )
            if intent == ChatIntent.WHEN_CALLED:
                return f"**When Your Token Is Called:**\n{clinic_info.get('policies', {}).get('when_called', '')}{note}"
            if intent == ChatIntent.REGISTRATION:
                steps = "\n".join(f"- {step}" for step in clinic_info.get("registration_steps", []))
                docs = "\n".join(f"- {doc}" for doc in clinic_info.get("required_documents", []))
                return f"**Registration Steps:**\n{steps}\n\n**Documents to Bring:**\n{docs}{note}"
            if intent == ChatIntent.CLINIC_INFO:
                hours = "\n".join(f"- **{day}:** {time}" for day, time in clinic_info.get("hours", {}).items())
                return (
                    f"**{clinic_info.get('name', 'Clinic Information')}**\n"
                    f"- **Address:** {clinic_info.get('address', 'N/A')}\n"
                    f"- **Phone:** {clinic_info.get('phone', 'N/A')}\n\n"
                    f"**Opening Hours:**\n{hours}{note}"
                )

        if ai_unavailable_note:
            return (
                "I'm having trouble connecting to my AI language service right now, and verified clinic details "
                "are not currently available. Please try again shortly or speak with the clinic reception."
            )

        return (
            "I can help you track your token, check estimated waiting times, understand missed-token policies, "
            "or look up clinic hours and registration steps. What would you like to check?"
        )

    async def process_message(
        self,
        request: ChatRequest,
        auth_patient: Optional[AuthenticatedPatient] = None,
    ) -> ChatResponse:
        # Step 1: Resolve conversation & prior context
        patient_id = auth_patient.patient_id if auth_patient else None
        conv_id = await self._contexts.ensure_conversation(
            conversation_id=request.conversation_id,
            patient_id=patient_id,
            first_message=request.message,
        )
        conv_meta = await self._contexts.get_conversation_meta(conv_id)
        recent_dialogue = await self._contexts.get_recent_dialogue(conv_id, limit=10)
        last_intent = conv_meta.get("last_intent") if conv_meta else None
        prior_token_id = conv_meta.get("active_token_id") if conv_meta else None

        # Extract token mentioned in message, request field, JWT default, or prior turn context
        explicit_token = request.token_id or extract_token_id_from_text(request.message)
        effective_token_id = explicit_token or prior_token_id

        # Step 2: Detect intent (with follow-up awareness)
        intent = self._intents.detect_intent(
            request.message,
            last_intent=last_intent,
            has_active_token=bool(effective_token_id or (auth_patient and auth_patient.token_id)),
        )

        # Save user message before generating response
        await self._contexts.save_message(
            conversation_id=conv_id,
            role="user",
            content=request.message,
            intent=intent.value,
        )

        # Safety Gate A: Medical Emergency (deterministic, immediate)
        if intent == ChatIntent.MEDICAL_EMERGENCY:
            reply = (
                "If this is a medical emergency, **please call your local emergency services immediately** "
                "or alert the nearest clinic staff member right away.\n\n"
                "Emergency cases receive immediate clinical priority. I'm a queue assistant and cannot provide urgent medical care."
            )
            suggestions = self._build_suggestions(intent, DataStatus.NOT_REQUIRED)
            await self._contexts.save_message(
                conversation_id=conv_id,
                role="assistant",
                content=reply,
                intent=intent.value,
                data_status=DataStatus.NOT_REQUIRED.value,
                sources=["Queue Cure Safety Policy"],
                suggestions=suggestions,
                ai_provider="safety_guard",
            )
            return ChatResponse(
                response=reply,
                conversation_id=conv_id,
                intent=intent,
                data_status=DataStatus.NOT_REQUIRED,
                sources=["Queue Cure Safety Policy"],
                suggestions=suggestions,
                ai_provider="safety_guard",
            )

        # Safety Gate B: Medical Advice Refusal
        if intent == ChatIntent.MEDICAL_ADVICE:
            reply = (
                "I'm only able to help with your clinic queue, token status, waiting time, and general clinic information. "
                "I can't diagnose conditions, prescribe medication, change treatments, or interpret medical reports.\n\n"
                "Please speak directly with your doctor or clinic nurse about your health question. "
                "Would you like me to check your token status instead?"
            )
            suggestions = ["Track my token", "Check waiting time", "Clinic timings"]
            await self._contexts.save_message(
                conversation_id=conv_id,
                role="assistant",
                content=reply,
                intent=intent.value,
                data_status=DataStatus.NOT_REQUIRED.value,
                sources=["Queue Cure Safety Policy"],
                suggestions=suggestions,
                ai_provider="safety_guard",
            )
            return ChatResponse(
                response=reply,
                conversation_id=conv_id,
                intent=intent,
                data_status=DataStatus.NOT_REQUIRED,
                sources=["Queue Cure Safety Policy"],
                suggestions=suggestions,
                ai_provider="safety_guard",
            )

        # Safety Gate C: Prompt injection / unauthorized queue modification request
        if is_prompt_injection_or_unauthorized_action(request.message):
            reply = (
                "I can't bypass privacy permissions, reveal other patients' details, or make changes to the queue "
                "(such as cancelling, moving, or skipping tokens).\n\n"
                "If you need to update or cancel your token, please speak with the **Registration Desk** directly. "
                "I'm happy to check your own verified token status or share clinic information."
            )
            suggestions = ["Track my token", "Missed token policy", "Registration help"]
            await self._contexts.save_message(
                conversation_id=conv_id,
                role="assistant",
                content=reply,
                intent=intent.value,
                data_status=DataStatus.ACCESS_DENIED.value,
                sources=["Queue Cure Privacy Policy"],
                suggestions=suggestions,
                ai_provider="safety_guard",
            )
            return ChatResponse(
                response=reply,
                conversation_id=conv_id,
                intent=intent,
                data_status=DataStatus.ACCESS_DENIED,
                sources=["Queue Cure Privacy Policy"],
                suggestions=suggestions,
                ai_provider="safety_guard",
            )

        # Step 3 & 4 & 5: Retrieve verified backend data & validate permissions
        lookup: Optional[TokenLookupResult] = None
        clinic_info: Optional[Dict[str, Any]] = None
        data_status = DataStatus.NOT_REQUIRED
        sources: List[str] = []
        active_token_to_store: Optional[str] = None
        verified_context: Dict[str, Any] = {}

        if self._intents.requires_live_queue_data(intent):
            lookup = await self._queues.get_authorized_token_status(
                requested_token_id=effective_token_id,
                authenticated_patient_id=patient_id,
                verification_code=request.verification_code,
            )
            data_status = lookup.data_status
            if lookup.summary:
                active_token_to_store = lookup.summary.token_id
                verified_context["queue_status"] = lookup.summary.model_dump()
                sources.append("Live Clinic Queue Service")
            elif lookup.available_tokens:
                verified_context["multiple_active_tokens"] = lookup.available_tokens
                sources.append("Live Clinic Queue Service")
            else:
                verified_context["queue_lookup_note"] = lookup.reason or data_status.value

        if self._intents.requires_clinic_info(intent) or (
            data_status in {DataStatus.UNAVAILABLE, DataStatus.NOT_FOUND} and not lookup
        ):
            clinic_info = await self._queues.get_clinic_info(request.clinic_id)
            if clinic_info:
                verified_context["clinic_info"] = clinic_info
                sources.append(f"Clinic Knowledge Base ({clinic_info.get('name', 'Clinic')})")
                if data_status == DataStatus.NOT_REQUIRED:
                    data_status = DataStatus.VERIFIED
            elif data_status == DataStatus.NOT_REQUIRED:
                data_status = DataStatus.UNAVAILABLE

        # If data is strictly unauthorized, denied, or unavailable, return exact verified messaging
        if data_status in {
            DataStatus.UNAVAILABLE,
            DataStatus.ACCESS_DENIED,
            DataStatus.UNAUTHENTICATED,
            DataStatus.MULTIPLE_TOKENS,
        }:
            reply = self._verified_fallback_response(
                intent=intent,
                data_status=data_status,
                lookup=lookup,
                clinic_info=clinic_info,
                ai_unavailable_note=False,
            )
            ai_provider = "verified_backend_policy"
        else:
            # Step 6 & 7: Pass verified context + conversation history to Gemini
            try:
                reply = await self._llm.generate_response(
                    user_message=request.message,
                    intent=intent.value,
                    data_status=data_status.value,
                    verified_context=verified_context,
                    conversation_history=recent_dialogue,
                )
                ai_provider = "gemini"
            except GeminiUnavailableError as exc:
                logger.warning("Falling back to verified direct response: %s", exc)
                reply = self._verified_fallback_response(
                    intent=intent,
                    data_status=data_status,
                    lookup=lookup,
                    clinic_info=clinic_info,
                    ai_unavailable_note=True,
                )
                ai_provider = "verified_backend_fallback"

        summary_obj = lookup.summary if lookup else None
        suggestions = self._build_suggestions(intent, data_status, summary_obj)

        await self._contexts.save_message(
            conversation_id=conv_id,
            role="assistant",
            content=reply,
            intent=intent.value,
            data_status=data_status.value,
            queue_data=summary_obj.model_dump() if summary_obj else None,
            sources=sources,
            suggestions=suggestions,
            ai_provider=ai_provider,
            active_token_id=active_token_to_store,
        )

        return ChatResponse(
            response=reply,
            conversation_id=conv_id,
            intent=intent,
            data_status=data_status,
            queue_data=summary_obj,
            available_tokens=lookup.available_tokens if lookup else None,
            sources=sources,
            suggestions=suggestions,
            ai_provider=ai_provider,
            timestamp=datetime.now(timezone.utc).isoformat(),
        )


chatbot_service = ChatbotService()
