from __future__ import annotations

import asyncio
from typing import Any

import chromadb
from fastapi import APIRouter, Depends, status
from fastapi.responses import JSONResponse
from pydantic import SecretStr

from src.config.settings import Settings, get_settings
from src.services.llm_factory import LLMFactory

router = APIRouter(tags=["health"])


def _check_data_dirs(settings: Settings) -> dict[str, Any]:
    """Verify that the data directories exist and are writable."""
    dirs = [
        ("data_dir", settings.data_dir),
        ("conversations_dir", settings.conversations_dir),
        ("extracted_data_dir", settings.extracted_data_dir),
    ]
    for name, path in dirs:
        try:
            path.mkdir(parents=True, exist_ok=True)
            probe = path / ".ready"
            probe.write_text("")
            probe.unlink()
        except Exception as exc:  # pragma: no cover - filesystem failure paths
            return {"status": "error", "detail": f"{name} not writable: {exc}"}
    return {"status": "ok"}


async def _check_chroma(settings: Settings) -> dict[str, Any]:
    """Verify connectivity to ChromaDB when RAG is enabled."""
    if not settings.enable_rag:
        return {"status": "skipped", "detail": "RAG is disabled"}

    def _heartbeat() -> dict[str, Any]:
        try:
            client = chromadb.HttpClient(
                host=settings.chroma_host,
                port=settings.chroma_port,
            )
            client.heartbeat()
            return {"status": "ok"}
        except Exception as exc:  # pragma: no cover - external dependency failure
            return {"status": "error", "detail": str(exc)}

    try:
        return await asyncio.wait_for(
            asyncio.to_thread(_heartbeat),
            timeout=settings.rag_timeout_seconds,
        )
    except asyncio.TimeoutError:
        return {
            "status": "error",
            "detail": f"Chroma heartbeat timed out after {settings.rag_timeout_seconds}s",
        }


def _secret_value(key: SecretStr | str | None) -> str | None:
    if key is None:
        return None
    if isinstance(key, SecretStr):
        return key.get_secret_value()
    return key


async def _check_llm_provider(provider: str, settings: Settings) -> dict[str, Any]:
    """Check whether an LLM provider is configured and optionally reachable."""
    if not LLMFactory.has_credentials(provider, settings):
        return {"status": "error", "detail": "credentials not configured"}

    if not settings.readiness_check_llm_reachability:
        return {"status": "ok", "detail": "credentials configured"}

    try:
        if provider == "openai":
            from openai import AsyncOpenAI

            client = AsyncOpenAI(
                api_key=_secret_value(settings.openai_api_key),
                base_url=settings.openai_base_url,
            )
            await client.models.list()
        elif provider == "kimi":
            from openai import AsyncOpenAI

            client = AsyncOpenAI(
                api_key=_secret_value(settings.kimi_api_key),
                base_url=settings.kimi_base_url,
                timeout=30,
                max_retries=0,
            )
            await client.models.list()
        elif provider == "gemini":
            import google.generativeai as genai

            genai.configure(api_key=_secret_value(settings.gemini_api_key))
            await asyncio.to_thread(genai.list_models)
        return {"status": "ok", "detail": "reachable"}
    except Exception as exc:  # pragma: no cover - provider failure
        return {"status": "degraded", "detail": f"unreachable: {exc}"}


@router.get("/health")
async def health() -> dict[str, str]:
    """Liveness probe. Returns a minimal OK response."""
    return {"status": "ok"}


@router.get("/ready")
async def ready(settings: Settings = Depends(get_settings)) -> JSONResponse:
    """Readiness probe. Verifies data, Chroma (if enabled) and LLM providers."""
    data_check = _check_data_dirs(settings)
    chroma_check = await _check_chroma(settings)

    provider_names = settings.available_providers
    provider_checks: dict[str, dict[str, Any]] = {}
    for provider in ["openai", "kimi", "gemini"]:
        if provider in provider_names:
            provider_checks[provider] = await _check_llm_provider(provider, settings)
        else:
            provider_checks[provider] = {
                "status": "skipped",
                "detail": "not configured",
            }

    checks = {
        "data": data_check,
        "chroma": chroma_check,
        "llm_providers": provider_checks,
    }

    has_error = (
        data_check["status"] == "error"
        or chroma_check["status"] == "error"
    )
    has_degraded = any(
        p.get("status") in {"degraded", "error"}
        for p in provider_checks.values()
        if p.get("status") != "skipped"
    ) or chroma_check["status"] == "degraded"

    if has_error:
        overall = "unready"
    elif has_degraded or not provider_names:
        overall = "degraded"
    else:
        overall = "ready"

    # Only "ready" returns HTTP 200. Anything else (degraded/unready) returns
    # HTTP 503 so container orchestrators can treat the pod as not ready.
    code = (
        status.HTTP_200_OK
        if overall == "ready"
        else status.HTTP_503_SERVICE_UNAVAILABLE
    )

    return JSONResponse(
        status_code=code,
        content={
            "status": overall,
            "checks": checks,
        },
    )
