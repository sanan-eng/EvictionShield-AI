"""Environment configuration; models must be explicitly selected."""

import os
from urllib.parse import urlsplit

from core.llm.base import Provider
from core.llm.exceptions import LLMError
from core.llm.providers import gemini, groq, ollama, openrouter


def configured() -> dict[str, Provider]:
    providers: dict[str, Provider] = {}
    primary = os.getenv("LLM_PROVIDER", "ollama")
    for name, module in [
        ("groq", groq),
        ("gemini", gemini),
        ("openrouter", openrouter),
        ("ollama", ollama),
    ]:
        model = os.getenv(name.upper() + "_MODEL") or (
            os.getenv("LLM_MODEL") if name == primary else None
        )
        key = os.getenv(name.upper() + "_API_KEY", "")
        if not model or (name != "ollama" and not key):
            continue
        if name == "ollama":
            base = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/")
            parsed = urlsplit(base)
            if (
                parsed.scheme != "http"
                or parsed.hostname not in ("localhost", "127.0.0.1", "::1")
                or parsed.username
                or parsed.password
                or parsed.query
                or parsed.fragment
                or parsed.path
            ):
                raise LLMError("Ollama URL must be local HTTP")
            providers[name] = ollama.create(model, url=base + "/api/generate")
        else:
            providers[name] = module.create(model, key)
    return providers
