"""gemini chat adapter."""

from core.llm.providers.compatible import CompatibleProvider


def create(
    model: str,
    key: str = "",
    url: str = "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
) -> CompatibleProvider:
    return CompatibleProvider("gemini", model, url, key, hosted=True)
