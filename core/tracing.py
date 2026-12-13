"""Opt-in Langfuse telemetry: allowlisted aggregate metadata only, no content."""

import os
from typing import Literal


def trace_completion(status: Literal["success", "failure"], elapsed: float) -> None:
    if os.getenv("LANGFUSE_ENABLED", "false").lower() != "true":
        return
    try:
        from langfuse import Langfuse  # type: ignore[import-not-found]

        client = Langfuse()
        client.trace(
            name="structured-completion",
            metadata={"status": status, "elapsed_ms": round(elapsed * 1000)},
        )
        client.flush()
    except Exception:
        # Telemetry is optional; never print exception payloads.
        return
