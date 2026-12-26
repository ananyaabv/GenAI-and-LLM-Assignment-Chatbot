"""MongoDB connection manager with explicit availability tracking."""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Optional

from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase

from app.config import Settings, get_settings

logger = logging.getLogger(__name__)


class DatabaseManager:
    """Manages async MongoDB lifecycle and optional development seed data."""

    def __init__(self, settings: Optional[Settings] = None) -> None:
        self._settings = settings or get_settings()
        self.client: Optional[AsyncIOMotorClient] = None
        self.db: Optional[Any] = None
        self.status: str = "unconfigured"
        self.last_error: Optional[str] = None

    @property
    def is_connected(self) -> bool:
        return self.db is not None and self.status == "connected"

    async def connect(self) -> None:
        """Attempt to connect to MongoDB without crashing if unavailable."""
        if not self._settings.mongodb_configured:
            self.status = "unconfigured"
            self.last_error = "MONGODB_URI is not configured."
            logger.warning("MongoDB is not configured (MONGODB_URI empty).")
            return

        try:
            self.client = AsyncIOMotorClient(
                self._settings.mongodb_uri,
                serverSelectionTimeoutMS=self._settings.mongodb_server_selection_timeout_ms,
            )
            await self.client.admin.command("ping")
            self.db = self.client[self._settings.mongodb_db_name]
            self.status = "connected"
            self.last_error = None
            logger.info("Connected to MongoDB database '%s'.", self._settings.mongodb_db_name)

            await self._ensure_indexes()
            if self._settings.app_env == "development" and self._settings.seed_dev_data:
                await self._seed_dev_data_if_empty()
        except Exception as exc:
            self.db = None
            self.status = "unavailable"
            self.last_error = str(exc)
            logger.warning("MongoDB unavailable: %s", exc)

    async def disconnect(self) -> None:
        if self.client is not None:
            self.client.close()
        self.client = None
        self.db = None
        if self.status == "connected":
            self.status = "disconnected"

    async def ping(self) -> bool:
        if self.client is None or self.db is None:
            return False
        try:
            await self.client.admin.command("ping")
            self.status = "connected"
            self.last_error = None
            return True
        except Exception as exc:
            self.status = "unavailable"
            self.last_error = str(exc)
            return False

    def set_database_for_testing(self, db: Any) -> None:
        """Inject an async-compatible database instance for automated tests."""
        self.db = db
        self.status = "connected"
        self.last_error = None

    async def _ensure_indexes(self) -> None:
        if self.db is None:
            return
        await self.db["conversations"].create_index("conversation_id", unique=True)
        await self.db["conversations"].create_index([("patient_id", 1), ("updated_at", -1)])
        await self.db["messages"].create_index([("conversation_id", 1), ("timestamp", 1)])
        await self.db["tokens"].create_index("token_id", unique=True)
        await self.db["tokens"].create_index([("patient_id", 1), ("status", 1)])
        await self.db["queues"].create_index("queue_id", unique=True)
        await self.db["clinics"].create_index("clinic_id", unique=True)
        await self.db["patients"].create_index("patient_id", unique=True)

    async def _seed_dev_data_if_empty(self) -> None:
        """Seed structured clinic/patient/token data only when MongoDB is empty in dev."""
        if self.db is None:
            return
        existing_clinic = await self.db["clinics"].find_one({"clinic_id": self._settings.default_clinic_id})
        if existing_clinic:
            return

        now_iso = datetime.now(timezone.utc).isoformat()
        await self.db["clinics"].insert_one(
            {
                "clinic_id": "clinic-main",
                "name": "Queue Cure Community Health Clinic",
                "address": "42 Wellness Avenue, Ground & First Floor",
                "phone": "+1 (555) 204-8890",
                "emergency_note": "For life-threatening emergencies, call local emergency services immediately or alert the nearest clinic staff member.",
                "hours": {
                    "Monday - Friday": "08:00 AM - 07:00 PM",
                    "Saturday": "08:30 AM - 03:00 PM",
                    "Sunday": "Closed (Emergency referrals only)",
                },
                "departments": [
                    {"name": "General Medicine", "floor": "Ground Floor", "room": "Rooms 101 - 103"},
                    {"name": "Pediatrics", "floor": "First Floor", "room": "Rooms 201 - 202"},
                    {"name": "Laboratory & Diagnostics", "floor": "Ground Floor", "room": "Wing B, Room 108"},
                    {"name": "Pharmacy", "floor": "Ground Floor", "room": "Near Main Exit"},
                    {"name": "Registration Desk", "floor": "Ground Floor", "room": "Main Lobby"},
                ],
                "facilities": [
                    "Wheelchair-accessible entrance and washrooms",
                    "Senior-citizen priority seating in the Main Lobby",
                    "Filtered drinking water dispenser",
                    "Free clinic Wi-Fi for registered visitors",
                ],
                "required_documents": [
                    "A valid government-issued photo ID",
                    "Clinic registration card or existing token number (if returning)",
                    "Insurance card or health coverage details (if applicable)",
                    "Previous prescriptions or lab reports relevant to today's visit",
                ],
                "registration_steps": [
                    "Bring your photo ID and any relevant documents to the Registration Desk in the Main Lobby.",
                    "Confirm your contact details and department with the desk staff.",
                    "Receive your printed or digital queue token number.",
                    "Wait comfortably in the seating area and watch the display or ask Queue Cure AI for live updates.",
                ],
                "policies": {
                    "missed_token": (
                        "If your token is called and missed, it is marked as skipped. "
                        "Please check in at the Registration Desk in the Main Lobby within 30 minutes "
                        "so staff can recall your token into the next available slot."
                    ),
                    "priority_handling": (
                        "Queues are normally served in token order. Medical emergencies receive immediate priority, "
                        "followed by senior citizens (65+), pregnant visitors, and patients needing mobility assistance, "
                        "as verified by clinic staff."
                    ),
                    "emergency_priority": (
                        "Patients with urgent or life-threatening symptoms are prioritized immediately by clinical triage. "
                        "If you feel sudden chest pain, difficulty breathing, or severe symptoms, please alert clinic staff right away."
                    ),
                    "senior_priority": (
                        "Senior citizens aged 65 and above qualify for priority seating and priority queue consideration "
                        "after informing the Registration Desk with valid ID."
                    ),
                    "cancelled_token": (
                        "Cancelled tokens are removed from the active queue. Please speak with the Registration Desk "
                        "if you need a new token issued for the same day."
                    ),
                    "when_called": (
                        "When your token is called, proceed promptly to the listed consultation room with your token "
                        "and any previous prescriptions or reports."
                    ),
                },
                "updated_at": now_iso,
            }
        )

        await self.db["patients"].insert_many(
            [
                {
                    "patient_id": "patient-1001",
                    "display_name": "Aarav Mehta",
                    "phone_last4": "4821",
                    "priority_category": "standard",
                },
                {
                    "patient_id": "patient-1002",
                    "display_name": "Meera Nair",
                    "phone_last4": "9104",
                    "priority_category": "senior",
                },
            ]
        )

        await self.db["queues"].insert_many(
            [
                {
                    "queue_id": "queue-gen-main",
                    "clinic_id": "clinic-main",
                    "department": "General Medicine",
                    "room": "Room 102",
                    "current_token_id": "GM-014",
                    "avg_consultation_minutes": 8,
                    "is_delayed": True,
                    "delay_reason": "Two urgent walk-in cases required extended consultation time.",
                    "active_token_order": ["GM-014", "GM-015", "GM-016", "GM-017", "GM-018", "GM-019"],
                    "status": "open",
                    "updated_at": now_iso,
                },
                {
                    "queue_id": "queue-ped-main",
                    "clinic_id": "clinic-main",
                    "department": "Pediatrics",
                    "room": "Room 201",
                    "current_token_id": "PD-008",
                    "avg_consultation_minutes": 10,
                    "is_delayed": False,
                    "delay_reason": None,
                    "active_token_order": ["PD-008", "PD-009", "PD-010"],
                    "status": "open",
                    "updated_at": now_iso,
                },
            ]
        )

        await self.db["tokens"].insert_many(
            [
                {
                    "token_id": "GM-018",
                    "patient_id": "patient-1001",
                    "clinic_id": "clinic-main",
                    "queue_id": "queue-gen-main",
                    "department": "General Medicine",
                    "room": "Room 102",
                    "status": "waiting",
                    "priority": "standard",
                    "verification_code": "4821",
                    "issued_at": now_iso,
                    "updated_at": now_iso,
                },
                {
                    "token_id": "PD-010",
                    "patient_id": "patient-1001",
                    "clinic_id": "clinic-main",
                    "queue_id": "queue-ped-main",
                    "department": "Pediatrics",
                    "room": "Room 201",
                    "status": "waiting",
                    "priority": "standard",
                    "verification_code": "4821",
                    "issued_at": now_iso,
                    "updated_at": now_iso,
                },
                {
                    "token_id": "GM-015",
                    "patient_id": "patient-1002",
                    "clinic_id": "clinic-main",
                    "queue_id": "queue-gen-main",
                    "department": "General Medicine",
                    "room": "Room 102",
                    "status": "approaching",
                    "priority": "senior",
                    "verification_code": "9104",
                    "issued_at": now_iso,
                    "updated_at": now_iso,
                },
            ]
        )
        logger.info("Seeded development clinic, patient, queue, and token records into MongoDB.")


db_manager = DatabaseManager()
