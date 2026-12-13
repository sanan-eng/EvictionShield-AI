"""openrouter chat adapter."""

from core.llm.providers.compatible import CompatibleProvider


def create(
    model: str, key: str = "", url: str = "https://openrouter.ai/api/v1/chat/completions"
) -> CompatibleProvider:
    return CompatibleProvider("openrouter", model, url, key, hosted=True)
