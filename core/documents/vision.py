"""Local vision path via the LLM gateway; raw images never go to hosted models."""

from pathlib import Path
from typing import Protocol


class LocalVision(Protocol):
    def transcribe(self, image: bytes) -> str: ...


def transcribe_photo(path: Path, provider: LocalVision) -> str:
    """Use an injected local vision adapter; caller must establish local transport."""
    return provider.transcribe(path.read_bytes())
