"""Scripted provider for deterministic tests."""

from dataclasses import dataclass, field

from core.llm.exceptions import LLMError


@dataclass
class FakeProvider:
    responses: list[str | Exception] = field(repr=False)
    name: str = "fake"
    model: str = "fixture"
    hosted: bool = False
    temperatures: list[float] = field(default_factory=list)

    def generate(self, prompt: str, temperature: float) -> str:
        self.temperatures.append(temperature)
        if not self.responses:
            raise LLMError("Fake responses exhausted")
        result = self.responses.pop(0)
        if isinstance(result, Exception):
            raise result
        return result
