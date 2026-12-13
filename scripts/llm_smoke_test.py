"""Explicitly send a harmless synthetic prompt to configured providers."""

import re
import time

from dotenv import load_dotenv
from pydantic import BaseModel

from core.llm import Gateway
from core.llm.config import configured
from core.llm.exceptions import LLMError


class Reply(BaseModel):
    message: str


def main() -> int:
    load_dotenv()
    try:
        providers = configured()
    except LLMError:
        print("Invalid provider configuration; check .env")
        return 1
    if not providers:
        print("No providers configured; set a model and key (if hosted) in .env.")
        return 1
    failed = False
    for name, provider in providers.items():
        start = time.monotonic()
        try:
            Gateway([provider], attempts=1).complete(
                "hello",
                Reply,
                public_synthetic=True,
                instructions='Copy the harmless word into the "message" field.',
            )
            status = "success"
        except LLMError as exc:
            match = re.fullmatch(
                r"No eligible provider returned valid structured output \(HTTP (\d{3})\)",
                str(exc),
            )
            status = (
                f"error: HTTP {match.group(1)}; check model/access settings"
                if match
                else "error: no valid response; check model, credentials and connectivity"
            )
            failed = True
        print(f"{name}: {status} ({time.monotonic() - start:.2f}s)")
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
