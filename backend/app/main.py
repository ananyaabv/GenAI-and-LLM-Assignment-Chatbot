"""FastAPI application entrypoint wrapped with Socket.IO ASGI server."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

import socketio
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import get_settings
from app.database import db_manager
from app.routes import chatbot, clinic_info, queue_context
from app.services.realtime_service import realtime_service

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    await db_manager.connect()
    yield
    await db_manager.disconnect()


def create_fastapi_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="Queue Cure AI Assistant API",
        description="Backend API for Queue Cure AI — Your Wait, Made Smarter.",
        version="1.0.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request, exc):
        logger.exception("Unhandled backend error: %s", exc)
        return JSONResponse(
            status_code=500,
            content={
                "detail": "Something went wrong while processing your request. Please try again shortly."
            },
        )

    app.include_router(chatbot.router)
    app.include_router(queue_context.router)
    app.include_router(clinic_info.router)

    @app.get("/")
    async def root() -> dict:
        return {
            "service": "Queue Cure AI Assistant",
            "tagline": "Your Wait, Made Smarter.",
            "health": "/api/chat/health",
        }

    return app


fastapi_app = create_fastapi_app()
app = socketio.ASGIApp(realtime_service.sio, other_asgi_app=fastapi_app)
