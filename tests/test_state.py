import pytest
from pydantic import ValidationError

from core.state import CaseState, Jurisdiction, RawInput


def test_isolated_defaults():
    a = CaseState(raw_input=RawInput())
    b = CaseState(raw_input=RawInput())
    a.flags.append("test")
    assert not b.flags


def test_invalid_jurisdiction():
    with pytest.raises(ValidationError):
        Jurisdiction(state="California", confidence=2)
