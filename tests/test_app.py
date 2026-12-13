from io import BytesIO

import pytest
from docx import Document

from app.demo import replay_facts
from app.export import export_draft
from app.session import delete_case, save_case
from core.documents.extractor import extract_bytes
from core.state import CaseState, Draft, RawInput


def test_export_gate():
    draft = Draft(title="Test", body="Edited content")
    with pytest.raises(ValueError):
        export_draft(draft, "pdf")
    draft.approved = True
    assert export_draft(draft, "pdf").startswith(b"%PDF")
    text = "\n".join(p.text for p in Document(BytesIO(export_draft(draft, "docx"))).paragraphs)
    assert "Edited content" in text and "REVIEW REQUIRED" in text


def test_replay_and_delete(tmp_path):
    facts = replay_facts()
    assert facts.tenant_name == "Fictional Tenant"
    case = CaseState(raw_input=RawInput(), facts=facts)
    path = save_case(case, tmp_path, "fictional strong passphrase")
    assert path.exists()
    delete_case(path)
    assert not path.exists()
    assert extract_bytes(b"example", ".txt") == "example"
