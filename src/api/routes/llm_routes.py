from fastapi import APIRouter, Depends

from src.api.rate_limiter import get_rate_limiter
from src.config.settings import Settings, get_settings
from src.infrastructure.llm.llm_catalog import get_models_for_provider
from src.models.schemas import (
    ModelOptionSchema,
    ProviderCatalogResponse,
    ProviderOptionSchema,
)

router = APIRouter(prefix="/providers", tags=["providers"])

# Providers list is cheap but should still be rate limited.
_provider_rate_limit = Depends(get_rate_limiter(max_requests=60, window_seconds=60))


@router.get(
    "",
    response_model=ProviderCatalogResponse,
    dependencies=[_provider_rate_limit],
)
async def get_providers(
    settings: Settings = Depends(get_settings),
) -> ProviderCatalogResponse:
    """Return available LLM providers and their models based on configured API keys."""
    providers: list[ProviderOptionSchema] = []
    display_names = {
        "openai": "OpenAI",
        "kimi": "Kimi",
        "gemini": "Gemini",
    }

    for provider_id in settings.available_providers:
        models = [
            ModelOptionSchema(id=cfg.model_id, name=cfg.display_name)
            for cfg in get_models_for_provider(provider_id)
        ]
        if not models:
            continue
        providers.append(
            ProviderOptionSchema(
                id=provider_id,
                name=display_names.get(provider_id, provider_id.capitalize()),
                models=models,
            )
        )
    return ProviderCatalogResponse(providers=providers)
