"""Production hardening regressions; fictional data, no network or model calls."""

from datetime import date, timedelta
from io import BytesIO
from unittest.mock import MagicMock, patch

import fitz
import pytest
from PIL import Image

from app.session import decrypt_case, encrypt_case, save_case
from app.workspace import manual_case, reopen_case
from core.documents.extractor import MAX_TEXT_CHARS, extract_bytes
from core.llm.exceptions import LLMError
from core.llm.providers.http import MAX_RESPONSE, post
from core.state import CaseState, DeadlineInputs, Draft, NoticeFacts, RawInput
from knowledge.index_store import Catalog, validate_freshness

PASSWORD = "long fictional passphrase"


def example_case():
    return CaseState(
        raw_input=RawInput(),
        facts=NoticeFacts(notice_type="rent_demand", tenant_name="Fictional Person"),
        facts_confirmed=True,
        deadline_inputs=DeadlineInputs(
            applicability_confirmed=True, review_answers={"court_papers_received": "yes"}
        ),
        drafts=[Draft(title="Fictional draft", body="Synthetic only", approved=True)],
    )


def test_encrypted_snapshot_roundtrip_and_no_plaintext(tmp_path):
    case = example_case()
    path = save_case(case, tmp_path, PASSWORD)
    encrypted = path.read_bytes()
    assert path.suffix == ".eshield"
    assert b"Fictional Person" not in encrypted
    assert encrypted != encrypt_case(case, PASSWORD)
    assert decrypt_case(encrypted, PASSWORD) == case
    with pytest.raises(ValueError, match="Incorrect passphrase"):
        decrypt_case(encrypted, "a different passphrase")
    with pytest.raises(ValueError, match="Incorrect passphrase"):
        decrypt_case(encrypted[:-1] + bytes([encrypted[-1] ^ 1]), PASSWORD)


def test_short_password_and_legacy_snapshot_rejected(tmp_path):
    with pytest.raises(ValueError):
        save_case(example_case(), tmp_path, "short")
    assert not list(tmp_path.iterdir())
    with pytest.raises(ValueError, match="Invalid encrypted snapshot"):
        decrypt_case(example_case().model_dump_json().encode(), PASSWORD)


def test_import_invalidates_approvals_and_preserves_court_signal():
    result = reopen_case(example_case())
    assert not result.facts_confirmed and not result.drafts and result.deadline is None
    assert not result.deadline_inputs.applicability_confirmed
    assert result.deadline_inputs.review_answers == {"court_papers_received": "yes"}
    assert result.facts.tenant_name == "Fictional Person"


def test_manual_path_needs_no_provider():
    with patch("app.workspace.configured", side_effect=AssertionError("No model calls")):
        case = manual_case(b"Tenant Name: Fictional Person\nService Date: December 9, 2026")
    assert case.facts is not None and case.facts.service_date == date(2026, 12, 9)
    assert not case.facts_confirmed and case.deadline is None
    assert manual_case().facts.notice_type == "unknown"


@pytest.mark.parametrize(
    "data,suffix",
    [(b"not pdf", ".pdf"), (b"x" * (MAX_TEXT_CHARS + 1), ".txt")],
    ids=["invalid-pdf", "oversize-text"],
)
def test_invalid_or_oversize_document_refused(data, suffix):
    with pytest.raises(ValueError):
        extract_bytes(data, suffix)


def test_huge_scan_rejected_before_rendering():
    with fitz.open() as pdf:
        pdf.new_page(width=50000, height=50000)
        data = pdf.tobytes()
    with pytest.raises(ValueError, match="megapixel"):
        extract_bytes(data, ".pdf")


def test_image_content_must_match_suffix():
    handle = BytesIO()
    Image.new("RGB", (10, 10)).save(handle, format="PNG")
    with pytest.raises(ValueError, match="format mismatch"):
        extract_bytes(handle.getvalue(), ".jpg")


def test_local_http_disables_proxy_and_redirects():
    with patch("core.llm.providers.http.build_opener") as opener:
        response = opener.return_value.open.return_value.__enter__.return_value
        response.read.return_value = b'{"response": "hello"}'
        assert post("http://localhost:11434/api/generate", {}, {})["response"] == "hello"
        redirect, proxy = opener.call_args.args
        assert redirect.redirect_request(None, None, 302, "", {}, "https://example.invalid") is None
        assert proxy.proxies == {}
        response.read.assert_called_once_with(MAX_RESPONSE + 1)


def test_http_rejects_cleartext_and_large_response():
    with patch("core.llm.providers.http.build_opener") as opener:
        with pytest.raises(LLMError):
            post("http://example.invalid", {}, {})
        opener.assert_not_called()
        response = opener.return_value.open.return_value.__enter__.return_value
        response.read.return_value = b"x" * (MAX_RESPONSE + 1)
        with pytest.raises(LLMError):
            post("https://example.invalid", {}, {})


def test_corpus_freshness():
    today = date(2026, 12, 13)
    cat = Catalog.model_construct(built_on=today)
    with pytest.raises(ValueError, match="build date"):
        validate_freshness(cat, [], as_of=today + timedelta(days=91))
    with pytest.raises(ValueError, match="build date"):
        validate_freshness(cat, [], as_of=today - timedelta(days=1))
    validate_freshness(cat, [], as_of=today + timedelta(days=90))
    chunk = MagicMock(retrieved_date=today + timedelta(days=1))
    with pytest.raises(ValueError, match="retrieval date"):
        validate_freshness(cat, [chunk], as_of=today + timedelta(days=1))


def test_manual_streamlit_review_reaches_fact_gate(monkeypatch):
    from pathlib import Path

    from streamlit.testing.v1 import AppTest

    monkeypatch.setenv("DEMO_MODE", "false")
    monkeypatch.setenv("WEB_SEARCH_ENABLED", "false")
    with (
        patch("core.llm.gateway.from_env", side_effect=AssertionError("No model calls")),
        patch("knowledge.index_store.load_local_retriever", return_value=(None, [])),
    ):
        app = AppTest.from_file(
            str(Path(__file__).resolve().parents[1] / "app/main.py"), default_timeout=30
        ).run()
        app.checkbox(key="consent").check().run()
        app.radio(key="entry_mode").set_value("manual").run()
        next(t for t in app.text_area if t.label.startswith("Optional:")).set_value(
            "Tenant Name: Fictional Person\nService Date: December 9, 2026"
        ).run()
        next(b for b in app.button if b.label == "Start review").click().run()
        app._run()
        assert not app.exception
        assert app.session_state.mode == "manual"
        assert app.session_state.graph.get_state(app.session_state.config).next == ("confirm",)
        assert not app.session_state.graph.get_state(app.session_state.config).values.get(
            "facts_confirmed"
        )
