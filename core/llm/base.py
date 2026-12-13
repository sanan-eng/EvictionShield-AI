"""Provider contract."""

from typing import Any, Protocol, runtime_checkable


class Provider(Protocol):
    name: str
    model: str
    hosted: bool

    def generate(self, prompt: str, temperature: float) -> str: ...


@runtime_checkable
class StructuredProvider(Protocol):
    """Optional native schema support; existing providers need not implement it."""

    def generate_structured(
        self, prompt: str, temperature: float, schema: dict[str, Any]
    ) -> str: ...
