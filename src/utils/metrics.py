from __future__ import annotations

from typing import TYPE_CHECKING

from prometheus_client import Counter, Histogram, Info

if TYPE_CHECKING:
    from fastapi import FastAPI

    from src.config.settings import Settings


LLM_REQUEST_DURATION = Histogram(
    "llm_request_duration_seconds",
    "Time spent calling the LLM provider",
    ["provider", "model"],
)

LLM_REQUEST_TOTAL = Counter(
    "llm_request_total",
    "Total LLM requests by provider, model and outcome",
    ["provider", "model", "status"],
)

RAG_RETRIEVAL_TOTAL = Counter(
    "rag_retrieval_total",
    "Total RAG retrievals by language and outcome",
    ["language", "result"],
)

ESCALATION_ATTEMPTS_TOTAL = Counter(
    "escalation_attempts_total",
    "Total sentiment-driven escalation attempts",
    ["sentiment"],
)

SPEECH_TRANSCRIPTION_DURATION = Histogram(
    "speech_transcription_duration_seconds",
    "Time spent transcribing audio",
    ["language"],
)

SPEECH_SYNTHESIS_DURATION = Histogram(
    "speech_synthesis_duration_seconds",
    "Time spent synthesizing speech",
    ["language"],
)

APP_INFO = Info(
    "app_info",
    "Application metadata",
)


def instrument_metrics(app: FastAPI, settings: Settings) -> None:
    """Instrument the FastAPI app with Prometheus RED metrics and expose /metrics."""
    if not settings.enable_metrics:
        return

    from prometheus_fastapi_instrumentator import Instrumentator

    instrumentator = Instrumentator()
    instrumentator.instrument(app).expose(
        app,
        endpoint=settings.metrics_endpoint,
        include_in_schema=True,
    )
    APP_INFO.info({"version": app.version, "title": app.title})
