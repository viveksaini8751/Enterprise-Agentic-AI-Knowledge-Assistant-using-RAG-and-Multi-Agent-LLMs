"""FastAPI application entry point with CORS, lifespan initialization, and centralized error handling."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from backend.api.routes import router as api_router
from backend.core.config import get_settings
from backend.core.logging import get_logger
from backend.database.session import init_db
from backend.services.document_service import ensure_builtin_corpus_registered
from backend.services.settings_service import get_runtime_settings

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Initialize relational database, persisted settings, and built-in corpus metadata."""
    init_db()
    get_runtime_settings()
    ensure_builtin_corpus_registered()
    logger.info("Enterprise AI Knowledge Hub backend initialized")
    yield


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description="Enterprise Agentic AI Knowledge Assistant using Hybrid RAG and LangGraph Multi-Agent LLMs",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(HTTPException)
    async def http_exception_handler(_: Request, exc: HTTPException):
        return JSONResponse(
            status_code=exc.status_code,
            content={"error": True, "detail": exc.detail, "status_code": exc.status_code},
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(_: Request, exc: Exception):
        logger.exception("Unhandled backend exception")
        return JSONResponse(
            status_code=500,
            content={
                "error": True,
                "detail": "An internal server error occurred.",
                "status_code": 500,
            },
        )

    app.include_router(api_router)
    return app


app = create_app()
