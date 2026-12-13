"""Native Ollama contract tests. No local or hosted model execution."""

from unittest.mock import patch

import pytest
from pydantic import BaseModel

from core.llm.base import StructuredProvider
from core.llm.config import configured
from core.llm.exceptions import LLMError
from core.llm.gateway import Gateway
from core.llm.providers.ollama import OLLAMA_URL, OllamaProvider, create


class Greeting(BaseModel):
    message: str


def test_native_schema_request_keeps_private_input_local():
    provider = create("gemma3:1b-it-qat")
    assert not provider.hosted
    assert isinstance(provider, StructuredProvider)
    with patch(
        "core.llm.providers.ollama.post",
        return_value={"done": True, "response": '{"message":"hello"}'},
    ) as transport:
        result = Gateway([provider], attempts=1).complete(
            "Fictional private input",
            Greeting,
            extraction=True,
            instructions="Copy the requested field values.",
        )
    assert result.message == "hello"
    url, body, headers = transport.call_args.args
    assert url == OLLAMA_URL
    assert headers == {}
    assert body["model"] == "gemma3:1b-it-qat"
    assert body["format"] == Greeting.model_json_schema()
    assert body["stream"] is False
    assert body["options"]["temperature"] == 0
    assert "Fictional private input" in body["prompt"]
    assert "<UNTRUSTED_DATA>" in body["prompt"]
    assert "Copy the requested field values." in body["prompt"]
    assert "Fields: message" in body["prompt"]
    assert '"properties"' not in body["prompt"]


def test_config_uses_native_url(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "ollama")
    monkeypatch.setenv("OLLAMA_MODEL", "gemma3:1b-it-qat")
    monkeypatch.setenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434/")
    provider = configured()["ollama"]
    assert isinstance(provider, OllamaProvider)
    assert provider.url == "http://127.0.0.1:11434/api/generate"


@pytest.mark.parametrize(
    "url",
    [
        "https://example.invalid/api/generate",
        "http://example.invalid/api/generate",
        "http://localhost:11434/v1/chat/completions",
        "http://user@localhost:11434/api/generate",
        "http://localhost:11434/api/generate?redirect=1",
        "http://localhost:bad/api/generate",
    ],
)
def test_reject_remote_or_incorrect_endpoint(url):
    with pytest.raises(LLMError):
        create("fixture", url=url)


@pytest.mark.parametrize(
    "payload",
    [
        {"done": False, "response": "{}"},
        {"done": True, "response": ""},
        {"done": True, "response": {"message": "hello"}},
        {"done": True, "response": "{}", "done_reason": "length"},
        {"done": True, "response": "{}", "error": "test error"},
    ],
)
def test_reject_incomplete_response(payload):
    with patch("core.llm.providers.ollama.post", return_value=payload):
        with pytest.raises(LLMError, match="Invalid or incomplete"):
            create("fixture").generate("hello", 0.0)


def test_plain_json_and_no_credential_header():
    with patch(
        "core.llm.providers.ollama.post",
        return_value={"done": True, "response": '{"message":"hello"}'},
    ) as transport:
        assert create("fixture", key="unused test-only key").generate("hello", 0.0)
    _, body, headers = transport.call_args.args
    assert body["format"] == "json"
    assert headers == {}


def test_schema_echo_is_not_accepted():
    with patch(
        "core.llm.providers.ollama.post",
        return_value={"done": True, "response": '{"properties":{"message":{"type":"string"}}}'},
    ):
        with pytest.raises(LLMError, match="No eligible provider"):
            Gateway([create("fixture")], attempts=1).complete(
                "fixture", Greeting, public_synthetic=True
            )
