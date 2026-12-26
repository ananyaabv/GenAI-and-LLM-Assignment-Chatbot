# Queue Cure AI Assistant — Backend

FastAPI + Google Gemini + MongoDB + Socket.IO backend for the Queue Cure AI patient chatbot.

## Setup

```bash
python -m venv .venv
.venv\Scripts\activate  # Windows
pip install -r requirements.txt
copy .env.example .env
```

Fill in `GEMINI_API_KEY` and `MONGODB_URI` in `backend/.env`.

## Run

```bash
uvicorn app.main:app --reload --port 8000
```

## Test

```bash
pytest -v
```

## Development Seed Credentials (when `MONGODB_URI` is connected & `SEED_DEV_DATA=true`)

- Patient **Aarav Mehta** (multiple active tokens: `GM-018`, `PD-010`) — Verification code (phone last 4): `4821`
- Patient **Meera Nair** (single active token: `GM-015`, senior priority) — Verification code (phone last 4): `9104`
