"""OpenAI-compatible chat transport."""

from dataclasses import dataclass, field

from core.llm.exceptions import LLMError
from core.llm.providers.http import post


@dataclass
class CompatibleProvider:
    name: str
    model: str
    url: str
    key: str = field(repr=False)
    hosted: bool = True

    def generate(self, prompt: str, temperature: float) -> str:
        result = post(
            self.url,
            {
                "model": self.model,
                "messages": [{"role": "user", "content": prompt}],
                "temperature": temperature,
            },
            {"Authorization": "Bearer " + self.key} if self.key else {},
        )
        try:
            content = result["choices"][0]["message"]["content"]
            if isinstance(content, str):
                return content
        except (KeyError, IndexError, TypeError):
            pass
        raise LLMError("Invalid chat response")
