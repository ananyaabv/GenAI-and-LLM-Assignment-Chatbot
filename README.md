# Queue Cure AI Assistant

> **Your Wait, Made Smarter.**

A dedicated, intelligent clinic queue chatbot built for patients. Queue Cure AI helps visitors track their active tokens, check estimated waiting times, understand queue delays, verify clinic opening hours and registration procedures, and receive real-time in-app queue updates through calm, natural conversation.

> **Scope note:** This repository contains **only the Queue Cure AI Chatbot application** (frontend + backend). It is intentionally not a clinic management dashboard, appointment booking platform, or receptionist portal.

---

## Problem Statement

Waiting at a clinic often causes uncertainty and frustration: patients wonder how many people are ahead of them, whether the queue is delayed, which consultation room to visit, or what happens if they accidentally miss their turn. Reception desks get interrupted with repetitive status checks while elderly or first-time visitors feel anxious.

**Queue Cure AI Assistant** solves this with one focused conversational interface grounded strictly in verified backend queue data — never guessing or inventing waiting times.

---

## Key Features

- **Natural-language queue assistance** powered by the **Google Gemini API** (`google-genai` SDK) through a secure FastAPI backend.
- **Strict factual grounding** — live token status, queue position, patients ahead, and waiting-time estimates are fetched from the backend before Gemini crafts a response. If live data is unavailable, the assistant states so honestly.
- **Context-aware follow-ups** — understands multi-turn questions like *"What about now?"* or *"How long will that take?"* within a conversation.
- **Patient privacy & token verification** — requires token ID + last 4 digits of registered phone number to issue a scoped JWT session. Cross-patient lookups are strictly denied.
- **Multiple active tokens handling** — asks the patient to pick which department/token they mean when more than one active token exists.
- **Real-time Socket.IO queue alerts** — room-scoped, deduplicated listeners for `queue_updated`, `token_called`, `token_completed`, `token_skipped`, `token_cancelled`, `priority_updated`, and `wait_time_updated`.
- **In-app notification toggle** — honest in-app alerts only (no fake SMS/WhatsApp claims).
- **Accessible, calm healthcare UI** — custom Deep Teal (`#123B3A`), Warm Coral (`#FF765E`), Soft Ivory (`#F7F5EF`), Mint (`#BDE8DF`), and Amber (`#F2C66D`) palette, WCAG AA contrast, 16px+ body typography, keyboard focus rings, icon + text status badges, and responsive mobile drawer.
- **Safety & Responsible AI** — immediate emergency guidance, medical advice refusal, prompt-injection resistance, and no LLM-driven queue mutations.

---

## Technology Stack

| Layer | Technology |
|---|---|
| Frontend | React 19, Vite, Tailwind CSS, Framer Motion, Lucide Icons, Socket.IO Client |
| Backend | Python 3.11+, FastAPI, Uvicorn, Pydantic v2 |
| AI / LLM | Google Gemini API (`google-genai`) |
| Database | MongoDB (`motor` / `pymongo` async driver) |
| Real-Time | Socket.IO (`python-socketio` ASGI server) |
| Auth | Scoped JWT (`PyJWT`) with constant-time credential verification |
| Testing | Pytest + Pytest-Asyncio + HTTPX `ASGITransport` |

---

## Architecture

```mermaid
flowchart LR
    Patient["Patient Browser (React + Vite)"] -->|"POST /api/chat (JWT optional)"| FastAPI["FastAPI Backend"]
    Patient <-->|"Socket.IO (room-scoped)"| SIO["python-socketio Server"]
    FastAPI --> Intent["Intent Service + Follow-up Context"]
    FastAPI --> Safety["Safety & Privacy Guards"]
    FastAPI --> Queue["Queue Service (MongoDB / External API)"]
    FastAPI --> Context["Conversation History Service (MongoDB)"]
    FastAPI -->|"Verified JSON Context + History"| Gemini["Google Gemini API"]
    Queue -->|"Verified Events"| SIO
```

### Grounded 8-Step Chat Workflow

1. Receive patient message (and optional JWT / conversation ID).
2. Load prior conversation context and detect intent (including follow-ups).
3. Run deterministic safety checks (medical emergencies, medical advice refusal, prompt-injection / queue-mutation blocking).
4. Determine whether live queue data or clinic knowledge base info is required.
5. Retrieve verified records from MongoDB (or configured external queue API) while enforcing patient ownership.
6. Return transparent policy messages when data is unavailable, unauthenticated, denied, or ambiguous.
7. Send **only verified context + recent dialogue** to Google Gemini with strict grounding system instructions.
8. Persist the turn (when MongoDB is connected) and return response, intent, data status, authorised queue summary, sources, and follow-up suggestions.

---

## Project Structure

```text
Queue-Cure-AI-Chatbot/
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   │   ├── ChatSidebar.jsx
│   │   │   ├── MessageBubble.jsx
│   │   │   ├── QueueStatusChip.jsx
│   │   │   ├── SafeMarkdown.jsx
│   │   │   ├── VerifyTokenModal.jsx
│   │   │   └── WelcomeScreen.jsx
│   │   ├── services/
│   │   │   ├── api.js
│   │   │   └── socket.js
│   │   ├── App.jsx
│   │   ├── index.css
│   │   └── main.jsx
│   ├── .env.example
│   ├── package.json
│   └── vite.config.js
├── backend/
│   ├── app/
│   │   ├── models/domain.py
│   │   ├── routes/
│   │   │   ├── chatbot.py
│   │   │   ├── clinic_info.py
│   │   │   └── queue_context.py
│   │   ├── schemas/chat.py
│   │   ├── services/
│   │   │   ├── chatbot_service.py
│   │   │   ├── context_service.py
│   │   │   ├── gemini_service.py
│   │   │   ├── intent_service.py
│   │   │   ├── queue_service.py
│   │   │   └── realtime_service.py
│   │   ├── utils/
│   │   │   ├── safety.py
│   │   │   └── security.py
│   │   ├── config.py
│   │   ├── database.py
│   │   └── main.py
│   ├── tests/test_chatbot.py
│   ├── .env.example
│   ├── pytest.ini
│   └── requirements.txt
├── .gitignore
└── README.md
```

---

## Environment Variables

### Backend (`backend/.env` — copy from `backend/.env.example`)

| Variable | Description | Default |
|---|---|---|
| `GEMINI_API_KEY` | Google Gemini API key (never commit or expose to frontend) | *(empty)* |
| `GEMINI_MODEL` | Gemini model name | `gemini-2.5-flash` |
| `MONGODB_URI` | MongoDB local or Atlas connection URI | *(empty)* |
| `MONGODB_DB_NAME` | Database name | `queue_cure_ai` |
| `QUEUE_DATA_SOURCE` | `mongodb`, `external_api`, or `unavailable` | `mongodb` |
| `EXTERNAL_QUEUE_API_URL` | Upstream clinic queue API base URL (if `external_api`) | *(empty)* |
| `JWT_SECRET` | Strong secret for signing patient session JWTs | change in prod |
| `INTERNAL_API_KEY` | Secret required for `POST /api/chat/queue-events/emit` | change in prod |
| `SEED_DEV_DATA` | Seeds sample clinic/patient/token docs only when MongoDB is empty in dev | `true` |
| `CORS_ORIGINS` | Comma-separated allowed frontend origins | `http://localhost:5173,http://127.0.0.1:5173` |

### Frontend (`frontend/.env` — copy from `frontend/.env.example`)

| Variable | Description | Default |
|---|---|---|
| `VITE_API_BASE_URL` | Backend REST base URL | `http://localhost:8000` |
| `VITE_SOCKET_URL` | Backend Socket.IO URL | `http://localhost:8000` |

---

## Setup & Execution

### 1. Backend

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate          # Windows (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt
copy .env.example .env          # macOS/Linux: cp .env.example .env
```

Edit `backend/.env` with your `GEMINI_API_KEY` and `MONGODB_URI`, then run:

```bash
uvicorn app.main:app --reload --port 8000
```

### 2. Frontend

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`.

---

## Database Setup (MongoDB)

When `MONGODB_URI` points to a local MongoDB instance or MongoDB Atlas cluster and `SEED_DEV_DATA=true` in `APP_ENV=development`, the backend automatically creates indexes and seeds sample records on first boot if the `clinics` collection is empty:

- **Aarav Mehta** (multiple active tokens: `GM-018` in General Medicine, `PD-010` in Pediatrics) — phone last 4 verification code: `4821`
- **Meera Nair** (single active token: `GM-015` in General Medicine, senior priority) — phone last 4 verification code: `9104`

If MongoDB is disconnected or unconfigured, `/api/chat/health` reports `database: "unconfigured"` or `"unavailable"`, and the chatbot honestly informs patients that live queue data is temporarily unavailable.

---

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/api/chat` | Send a patient message and receive a grounded AI response |
| `POST` | `/api/chat/verify-token` | Verify token ID + phone last 4 digits; returns scoped JWT |
| `GET` | `/api/chat/conversations` | List saved conversations visible to the current user |
| `GET` | `/api/chat/history/{conversation_id}` | Retrieve conversation messages (owner-checked) |
| `DELETE` | `/api/chat/history/{conversation_id}` | Delete a conversation (owner-checked) |
| `GET` | `/api/chat/token-status/{token_id}` | Get live verified token status (requires JWT or code) |
| `GET` | `/api/chat/clinic-info/{clinic_id}` | Get verified clinic hours, rooms, documents, and policies |
| `POST` | `/api/chat/queue-events/emit` | Internal webhook (`X-Internal-Api-Key`) for real-time queue events |
| `GET` | `/api/chat/health` | Health status of database, Gemini, queue source, and Socket.IO |

---

## Testing

### Backend Test Suite

```bash
cd backend
pytest -v
```

Covers all 7 required conversation scenarios (token tracking, waiting time, multi-turn context awareness, clinic hours, missed token policy, unavailable live data, privacy denial), plus multiple active tokens, medical advice & emergency safety, prompt-injection blocking, Gemini-unavailable fallback, Socket.IO deduplication, history CRUD, and health check.

### Frontend Build

```bash
cd frontend
npm run build
```

---

## Future Enhancements

- Multilingual patient conversations (regional language support + voice input/output for elderly patients).
- Official clinic EHR / hospital queue system webhooks with signed event replay protection.
- Optional opt-in SMS/WhatsApp provider integration (e.g., Twilio) with explicit consent.
- Accessibility screen-reader testing with VoiceOver and NVDA across mobile devices.
