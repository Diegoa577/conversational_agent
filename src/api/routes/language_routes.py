from fastapi import APIRouter

from src.utils.i18n import SUPPORTED_LANGUAGES

router = APIRouter(prefix="/languages", tags=["languages"])


@router.get("", response_model=list[str])
async def list_supported_languages() -> list[str]:
    """Return the ISO 639-1 language codes supported by the agent."""
    return sorted(SUPPORTED_LANGUAGES)
