from pathlib import Path

import pytest

from core.agents.document import analyze_notice
from core.agents.jurisdiction import resolve_address
from core.documents.extractor import extract
from core.llm.exceptions import LLMError
from core.llm.gateway import Gateway
from core.llm.providers.fake import FakeProvider


def test_pdf():
    assert "Fictional Tenant 0" in extract(Path("eval/notices/notice_00.pdf"))


def test_hosted_block():
    with pytest.raises(LLMError):
        analyze_notice("Tenant: Private Person", Gateway([FakeProvider([], hosted=True)]))


def test_fields():
    facts = analyze_notice("Type: unknown", Gateway([FakeProvider(['{"notice_type":"unknown"}'])]))
    assert facts.confidence["notice_type"] == 0


def test_zip():
    assert resolve_address("Imaginary Street, CA 90012").state == "CA"
    with pytest.raises(ValueError):
        resolve_address("Imaginary Street, NY 90012")
    with pytest.raises(ValueError):
        resolve_address("Imaginary Street")
