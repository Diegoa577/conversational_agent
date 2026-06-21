import os
from contextlib import asynccontextmanager
from pathlib import Path

import structlog
from fastapi import FastAPI, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor

from src.api.exception_handlers import EXCEPTION_HANDLERS
from src.api.i18n_helpers import get_request_language
from src.api.middleware.request_context import RequestContextMiddleware
from src.api.routes.conversation_routes import router as conversation_router
from src.api.routes.health import router as health_router
from src.api.routes.language_routes import router as language_router
from src.api.routes.llm_routes import router as llm_router
from src.api.routes.speech_routes import router as speech_router
from src.config import constants
from src.config.settings import get_settings
from src.utils.i18n import translate_frontend_build_not_found
from src.utils.logging import configure_logging
from src.utils.metrics import instrument_metrics
from src.utils.tracing import configure_tracing

# Disable ChromaDB client telemetry before any chromadb import to avoid spurious
# posthog warnings. The value is kept in constants so it is not another env var.
os.environ.setdefault("ANONYMIZED_TELEMETRY", constants.ANONYMIZED_TELEMETRY)

settings = get_settings()
configure_logging(settings)


@asynccontextmanager
async def lifespan(app: FastAPI):
    configure_tracing(settings)
    yield


app = FastAPI(
    title="Conversational Customer Support Agent",
    description="A DDD-backed FastAPI service that conducts customer support interviews using an LLM.",
    version="1.0.0",
    lifespan=lifespan,
)

for exc_type, handler in EXCEPTION_HANDLERS.items():
    app.add_exception_handler(exc_type, handler)

# CORS: origins are deployment-specific and come from .env; methods/headers are
# fixed by the API contract and live in constants.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        origin.strip()
        for origin in settings.cors_allow_origins.split(",")
        if origin.strip()
    ],
    allow_credentials=True,
    allow_methods=constants.CORS_ALLOW_METHODS,
    allow_headers=constants.CORS_ALLOW_HEADERS,
)

# API routers must be registered before instrumentation and the static catch-all.
app.include_router(health_router)
app.include_router(conversation_router)
app.include_router(language_router)
app.include_router(llm_router)
app.include_router(speech_router)

# Request context middleware runs inside the OTel span so that both request_id and
# trace_id are available to application logs.
app.add_middleware(RequestContextMiddleware)

# OpenTelemetry auto-instrumentation. The server_request_hook binds the trace_id to
# the structlog contextvars once a span is active.


def _server_request_hook(span, request) -> None:  # noqa: ARG001
    span_context = span.get_span_context()
    trace_id = format(span_context.trace_id, "032x") if span_context.is_valid else None
    structlog.contextvars.bind_contextvars(trace_id=trace_id)


FastAPIInstrumentor.instrument_app(app, server_request_hook=_server_request_hook)

instrument_metrics(app, settings)


# API routes are registered above, so they take precedence over this catch-all.
_frontend_dist = Path(__file__).resolve().parents[1] / "frontend" / "dist"


@app.get("/{full_path:path}", include_in_schema=False)
async def serve_frontend(request: Request, full_path: str) -> FileResponse:
    """Serve static files from the frontend build, falling back to index.html for SPA routing."""
    index_file = _frontend_dist / "index.html"
    if not index_file.exists():
        language = get_request_language(request)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=translate_frontend_build_not_found(language),
        )

    # Resolve the requested path and ensure it stays inside the frontend dist folder
    # to prevent path traversal attacks (e.g. GET /../../etc/passwd).
    file_path = (_frontend_dist / full_path).resolve()
    if not str(file_path).startswith(str(_frontend_dist.resolve())):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")

    if file_path.exists() and file_path.is_file():
        return FileResponse(file_path)

    return FileResponse(index_file)
