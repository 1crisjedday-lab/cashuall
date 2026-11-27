from typing import Optional

from google import genai

from app.core.config import get_settings


def get_gemini_client() -> Optional[genai.Client]:
    """Crea un cliente oficial google-genai únicamente si GEMINI_API_KEY está configurada."""
    settings = get_settings()
    if not settings.gemini_enabled:
        return None
    return genai.Client(api_key=settings.GEMINI_API_KEY)

