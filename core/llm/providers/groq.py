"""Groq-only requests transport and native structured output.

Other providers keep their existing transport, including the local Ollama
adapter. Never print response bodies, credentials or request prompts.
"""

from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlsplit

from core.llm.exceptions import LLMError, ProviderAccessError, RateLimitError
from core.llm.structured import strict_schema

GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
STRICT_MODELS = frozenset({"openai/gpt-oss-20b", "openai/gpt-oss-120b"})


class GroqHTTPError(LLMError):
    """Sanitized status only; never include the HTTP response."""

    def __init__(self, status: int) -> None:
        self.status = status
        super().__init__(f"Groq HTTP status {status}")


def post_groq(url: str, body: dict[str, Any], key: str) -> dict[str, Any]:
    """Use requests for Groq, refuse redirects, retain normal TLS verification."""
    parsed = urlsplit(url)
    if (
        parsed.scheme != "https"
        or parsed.hostname != "api.groq.com"
        or parsed.username
        or parsed.password
        or parsed.port not in (None, 443)
        or parsed.path != "/openai/v1/chat/completions"
        or parsed.query
        or parsed.fragment
    ):
        raise LLMError("Invalid Groq endpoint")
    try:
        import requests  # type: ignore[import-untyped]
    except ImportError:
        raise LLMError("Install the pinned requests dependency") from None
    try:
        response = requests.post(
            url,
            json=body,
            headers={"Authorization": "Bearer " + key},
            timeout=(10, 60),
            allow_redirects=False,
        )
        if response.status_code == 429:
            raise RateLimitError("Groq rate limited")
        if 400 <= response.status_code < 500:
            raise ProviderAccessError(response.status_code)
        if response.status_code != 200:
            raise GroqHTTPError(response.status_code)
        result = response.json()
        if not isinstance(result, dict):
            raise ValueError
        return result
    except LLMError:
        raise
    except (requests.RequestException, ValueError, TypeError):
        raise LLMError("Groq transport or JSON error") from None


@dataclass(frozen=True)
class GroqProvider:
    """Groq chat adapter, with schema enforcement on supported models."""

    model: str
    key: str = field(repr=False)
    url: str = GROQ_URL
    name: str = "groq"
    hosted: bool = True

    def _generate(
        self,
        prompt: str,
        temperature: float,
        response_format: dict[str, Any],
    ) -> str:
        result = post_groq(
            self.url,
            {
                "model": self.model,
                "messages": [{"role": "user", "content": prompt}],
                "temperature": temperature,
                "response_format": response_format,
                "max_completion_tokens": 2048,
            },
            self.key,
        )
        try:
            content = result["choices"][0]["message"]["content"]
            if isinstance(content, str) and content.strip():
                return content
        except (KeyError, IndexError, TypeError):
            pass
        raise LLMError("Invalid Groq response")

    def generate(self, prompt: str, temperature: float) -> str:
        """JSON object mode when no Pydantic schema is available."""
        return self._generate(prompt, temperature, {"type": "json_object"})

    def generate_structured(
        self,
        prompt: str,
        temperature: float,
        schema: dict[str, Any],
    ) -> str:
        """Send a strict-compatible schema; Pydantic still validates the response."""
        spec = strict_schema(schema) if self.model in STRICT_MODELS else None
        if spec is None:
            return self.generate(prompt, temperature)
        try:
            return self._generate(
                prompt,
                temperature,
                {
                    "type": "json_schema",
                    "json_schema": {"name": "reply", "strict": True, "schema": spec},
                },
            )
        except ProviderAccessError as exc:
            # One bounded JSON-object fallback for an unsupported request/schema.
            # Never downgrade access denial, credentials or rate-limit errors.
            if exc.status not in (400, 422):
                raise
            return self.generate(prompt, temperature)


def create(model: str, key: str = "", url: str = GROQ_URL) -> GroqProvider:
    """Build a Groq provider without contacting the service."""
    return GroqProvider(model=model, key=key, url=url)
