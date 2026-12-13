"""Native loopback Ollama adapter, with schema-constrained JSON output."""

from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlsplit

from core.llm.exceptions import LLMError
from core.llm.providers.http import post

OLLAMA_URL = "http://localhost:11434/api/generate"


@dataclass(frozen=True)
class OllamaProvider:
    """Keep local notice processing local and let Ollama constrain JSON syntax."""

    model: str
    url: str = OLLAMA_URL
    name: str = field(default="ollama", init=False)
    hosted: bool = field(default=False, init=False)
    schema_in_prompt: bool = field(default=False, init=False)

    def __post_init__(self) -> None:
        try:
            endpoint = urlsplit(self.url)
            if (
                endpoint.scheme != "http"
                or endpoint.hostname not in ("localhost", "127.0.0.1", "::1")
                or endpoint.username is not None
                or endpoint.password is not None
                or endpoint.path != "/api/generate"
                or endpoint.query
                or endpoint.fragment
                or endpoint.port == 0
            ):
                raise ValueError
        except ValueError:
            raise LLMError("Ollama must use a local HTTP /api/generate endpoint") from None

    def _generate(
        self, prompt: str, temperature: float, output_format: str | dict[str, Any]
    ) -> str:
        result = post(
            self.url,
            {
                "model": self.model,
                "prompt": prompt,
                "stream": False,
                "format": output_format,
                "options": {"temperature": temperature, "num_predict": 2048},
            },
            {},
        )
        content = result.get("response")
        if (
            result.get("error")
            or result.get("done") is not True
            or not isinstance(content, str)
            or not content.strip()
            or result.get("done_reason") == "length"
        ):
            raise LLMError("Invalid or incomplete local Ollama response")
        return content

    def generate(self, prompt: str, temperature: float) -> str:
        """Request JSON object output when no structured schema is supplied."""
        return self._generate(prompt, temperature, "json")

    def generate_structured(self, prompt: str, temperature: float, schema: dict[str, Any]) -> str:
        """Pass the schema to the native API, not as schema text in the prompt."""
        return self._generate(prompt, temperature, schema)


def create(model: str, key: str = "", url: str = OLLAMA_URL) -> OllamaProvider:
    """Build a local provider without contacting a server or sending API keys."""
    return OllamaProvider(model=model, url=url)
