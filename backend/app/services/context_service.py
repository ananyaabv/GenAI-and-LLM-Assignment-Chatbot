"""Conversation history and contextual state persistence."""

from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from app.database import DatabaseManager, db_manager

logger = logging.getLogger(__name__)


class ContextService:
    """Stores and retrieves conversation history and active turn context in MongoDB."""

    def __init__(self, db_mgr: DatabaseManager = db_manager) -> None:
        self._db_mgr = db_mgr

    def _title_from_message(self, message: str) -> str:
        clean = " ".join(message.strip().split())
        if len(clean) <= 44:
            return clean
        return f"{clean[:41].rstrip()}..."

    async def ensure_conversation(
        self,
        conversation_id: Optional[str],
        patient_id: Optional[str],
        first_message: str,
    ) -> str:
        conv_id = conversation_id.strip() if conversation_id and conversation_id.strip() else str(uuid.uuid4())
        if not self._db_mgr.is_connected:
            return conv_id

        existing = await self._db_mgr.db["conversations"].find_one({"conversation_id": conv_id})
        now_iso = datetime.now(timezone.utc).isoformat()
        if not existing:
            await self._db_mgr.db["conversations"].insert_one(
                {
                    "conversation_id": conv_id,
                    "patient_id": patient_id,
                    "title": self._title_from_message(first_message),
                    "active_token_id": None,
                    "last_intent": None,
                    "last_message_preview": first_message[:120],
                    "message_count": 0,
                    "created_at": now_iso,
                    "updated_at": now_iso,
                }
            )
        elif patient_id and not existing.get("patient_id"):
            await self._db_mgr.db["conversations"].update_one(
                {"conversation_id": conv_id},
                {"$set": {"patient_id": patient_id, "updated_at": now_iso}},
            )
        return conv_id

    async def get_conversation_meta(self, conversation_id: str) -> Optional[Dict[str, Any]]:
        if not self._db_mgr.is_connected:
            return None
        return await self._db_mgr.db["conversations"].find_one({"conversation_id": conversation_id}, {"_id": 0})

    async def get_messages(self, conversation_id: str, limit: int = 50) -> List[Dict[str, Any]]:
        if not self._db_mgr.is_connected:
            return []
        cursor = (
            self._db_mgr.db["messages"]
            .find({"conversation_id": conversation_id}, {"_id": 0})
            .sort("timestamp", 1)
            .limit(limit)
        )
        return await cursor.to_list(length=limit)

    async def get_recent_dialogue(self, conversation_id: str, limit: int = 10) -> List[Dict[str, str]]:
        if not self._db_mgr.is_connected:
            return []
        cursor = (
            self._db_mgr.db["messages"]
            .find({"conversation_id": conversation_id}, {"_id": 0, "role": 1, "content": 1, "timestamp": 1})
            .sort("timestamp", -1)
            .limit(limit)
        )
        docs = await cursor.to_list(length=limit)
        docs.reverse()
        return [{"role": d["role"], "content": d["content"]} for d in docs]

    async def save_message(
        self,
        conversation_id: str,
        role: str,
        content: str,
        intent: Optional[str] = None,
        data_status: Optional[str] = None,
        queue_data: Optional[Dict[str, Any]] = None,
        sources: Optional[List[str]] = None,
        suggestions: Optional[List[str]] = None,
        ai_provider: Optional[str] = None,
        active_token_id: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        now_iso = datetime.now(timezone.utc).isoformat()
        record = {
            "message_id": str(uuid.uuid4()),
            "conversation_id": conversation_id,
            "role": role,
            "content": content,
            "intent": intent,
            "data_status": data_status,
            "queue_data": queue_data,
            "sources": sources or [],
            "suggestions": suggestions or [],
            "ai_provider": ai_provider,
            "timestamp": now_iso,
        }
        if not self._db_mgr.is_connected:
            return record

        await self._db_mgr.db["messages"].insert_one(dict(record))
        update_fields: Dict[str, Any] = {
            "last_message_preview": content[:120],
            "updated_at": now_iso,
        }
        if intent:
            update_fields["last_intent"] = intent
        if active_token_id:
            update_fields["active_token_id"] = active_token_id

        await self._db_mgr.db["conversations"].update_one(
            {"conversation_id": conversation_id},
            {"$set": update_fields, "$inc": {"message_count": 1}},
        )
        return record

    async def list_conversations(self, patient_id: Optional[str] = None, limit: int = 30) -> List[Dict[str, Any]]:
        if not self._db_mgr.is_connected:
            return []
        query: Dict[str, Any] = {}
        if patient_id:
            query["$or"] = [{"patient_id": patient_id}, {"patient_id": None}]
        else:
            query["patient_id"] = None
        cursor = (
            self._db_mgr.db["conversations"]
            .find(query, {"_id": 0})
            .sort("updated_at", -1)
            .limit(limit)
        )
        return await cursor.to_list(length=limit)

    async def delete_conversation(self, conversation_id: str, patient_id: Optional[str] = None) -> bool:
        if not self._db_mgr.is_connected:
            return False
        conv = await self._db_mgr.db["conversations"].find_one({"conversation_id": conversation_id})
        if not conv:
            return False
        owner = conv.get("patient_id")
        if owner and owner != patient_id:
            raise PermissionError("You are not authorized to delete this conversation.")
        await self._db_mgr.db["messages"].delete_many({"conversation_id": conversation_id})
        await self._db_mgr.db["conversations"].delete_one({"conversation_id": conversation_id})
        return True


context_service = ContextService()
