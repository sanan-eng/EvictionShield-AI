"""Bounded JSON HTTP transport; never redirect credentials or private content."""

import json
from typing import Any
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

from core.llm.exceptions import LLMError, RateLimitError

MAX_RESPONSE = 2_000_000


class _NoRedirect(HTTPRedirectHandler):
    """Refuse remote redirects, including a loopback-to-internet redirect."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):  # type: ignore[no-untyped-def]
        return None


def post(url: str, body: dict[str, Any], headers: dict[str, str]) -> dict[str, Any]:
    """Allow HTTPS or direct loopback HTTP; never proxy local inference."""
    try:
        parsed = urlsplit(url)
        local = parsed.scheme == "http" and parsed.hostname in ("localhost", "127.0.0.1", "::1")
        if (
            (parsed.scheme != "https" and not local)
            or not parsed.hostname
            or parsed.username
            or parsed.password
            or parsed.fragment
            or (not local and parsed.port not in (None, 443))
        ):
            raise ValueError
        request = Request(
            url, json.dumps(body).encode(), {**headers, "Content-Type": "application/json"}
        )
        opener = (
            build_opener(_NoRedirect(), ProxyHandler({})) if local else build_opener(_NoRedirect())
        )
        with opener.open(request, timeout=120) as response:
            raw = response.read(MAX_RESPONSE + 1)
            if len(raw) > MAX_RESPONSE:
                raise ValueError
            result = json.loads(raw)
        if not isinstance(result, dict):
            raise ValueError
        return result
    except HTTPError as exc:
        if exc.code == 429:
            raise RateLimitError("Provider rate limited") from None
        raise LLMError(f"Provider HTTP status {exc.code}") from None
    except (OSError, ValueError, TypeError):
        raise LLMError("Provider transport or JSON error") from None
