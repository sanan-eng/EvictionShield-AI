"""Session-independent workflow entry points for the Streamlit workspace."""

from collections.abc import Callable
from hashlib import sha256
from pathlib import Path
from typing import Any, Literal

from core.agents.document import ExtractionOutcome, analyze_notice, analyze_with_diagnostics
from core.agents.fast_document import analyze_fast_notice
from core.agents.jurisdiction import resolve_address
from core.documents.extractor import extract_bytes
from core.llm.config import configured
from core.llm.gateway import Gateway
from core.safety.fast_preview import PreparedFastNotice, prepare_fast_notice
from core.state import CaseState, DeadlineInputs, Jurisdiction, NoticeFacts, RawInput

ROOT = Path(__file__).resolve().parents[1]
Mode = Literal["private", "fast", "manual", "live_sample", "offline"]
# Only these immutable, original published PDFs use synthetic hosted extraction.
SAMPLES = (
    ("CA", "notice_00.pdf", "6c0eccb4a681518c4406284af0607851c289eb4dd04465bbdb9e057bec71b45b"),
    ("NY", "notice_01.pdf", "53b34d868982c6dd77c35ee22742638068b997da8a13969852cd64ec3aa62a96"),
)


def sample_bytes(state: str, root: Path = ROOT) -> bytes:
    """Load an allowlisted sample only after checking the original SHA-256."""
    for code, filename, digest in SAMPLES:
        if state == code:
            path = root / "eval" / "notices" / filename
            if path.stat().st_size > 20 * 1024 * 1024:
                raise ValueError("Sample exceeds file budget")
            data = path.read_bytes()
            if sha256(data).hexdigest() != digest:
                raise ValueError("Original fictional sample has changed")
            return data
    raise ValueError("Unknown fictional sample")


def live_sample_facts(state: str, gateway: Gateway) -> NoticeFacts:
    """Run actual inference on a fixed bundled sample, never an uploaded file."""
    return analyze_notice(extract_bytes(sample_bytes(state), ".pdf"), gateway, synthetic=True)


def private_facts(data: bytes, suffix: str, gateway: Gateway) -> NoticeFacts:
    """Process real inputs through the existing local-only extraction path."""
    text = extract_bytes(data, suffix)
    if not text.strip():
        raise ValueError("Empty notice")
    return analyze_notice(text, gateway, synthetic=False)


def fast_gateway() -> Gateway:
    """Use the specifically configured Groq model, even if Ollama is primary."""
    provider = configured().get("groq")
    if provider is None or not provider.hosted:
        raise ValueError("Set GROQ_API_KEY and GROQ_MODEL before choosing fast mode")
    return Gateway([provider], attempts=2)


def prepare_fast_input(
    data: bytes, suffix: str, model: str, *, additional: tuple[str, ...] = ()
) -> PreparedFastNotice:
    """Read file/OCR locally and prepare the masked notice without inference."""
    return prepare_fast_notice(extract_bytes(data, suffix), model, additional=additional)


def fast_facts(
    prepared: PreparedFastNotice, gateway: Gateway, *, approved_fingerprint: str | None
) -> NoticeFacts:
    """Use the approved masked payload via the dedicated Groq path."""
    return analyze_fast_notice(prepared, gateway, approved_fingerprint=approved_fingerprint).facts


def private_review(data: bytes, suffix: str, gateway: Gateway) -> ExtractionOutcome:
    """Extract notice facts and timing from one local document read."""
    text = extract_bytes(data, suffix)
    if not text.strip():
        raise ValueError("Empty notice")
    return analyze_with_diagnostics(text, gateway, synthetic=False)


def live_sample_review(state: str, gateway: Gateway) -> ExtractionOutcome:
    """Extract facts and timing only from a fixed fictional sample."""
    return analyze_with_diagnostics(
        extract_bytes(sample_bytes(state), ".pdf"), gateway, synthetic=True
    )


def fast_review(
    prepared: PreparedFastNotice, gateway: Gateway, *, approved_fingerprint: str | None
) -> ExtractionOutcome:
    """Carry local deadline evidence through the exact approved fast-mode path."""
    return analyze_fast_notice(prepared, gateway, approved_fingerprint=approved_fingerprint)


def manual_case(data: bytes | None = None, suffix: str = ".txt") -> CaseState:
    """Use literal labels only; no model, guessed classification or provider calls."""
    from core.documents.deadline_details import extract_deadline_inputs
    from core.documents.validate_fields import validate_extracted_fields
    from core.safety.injection import strip_instructions

    text = strip_instructions(extract_bytes(data, suffix)) if data is not None else ""
    facts, _ = validate_extracted_fields(text, NoticeFacts(notice_type="unknown"))
    return initial_case(facts, deadline_inputs=extract_deadline_inputs(text))


def reopen_case(saved: CaseState) -> CaseState:
    """Import only facts and printed timing; invalidate approvals and previous conclusions."""
    if saved.facts is None:
        raise ValueError("No notice facts in snapshot.")
    location = saved.jurisdiction
    if location:
        location = location.model_copy(
            update={
                "confidence": 0.0,
                "local_rules_flags": list(set(location.local_rules_flags) | {"CONFIRM_LOCATION"}),
            }
        )
    timing = saved.deadline_inputs.model_copy(
        update={
            "applicability_confirmed": False,
            "review_answers": (
                {"court_papers_received": "yes"}
                if saved.facts.notice_type == "petition_summons"
                or "summons" in saved.flags
                or saved.deadline_inputs.review_answers.get("court_papers_received") == "yes"
                else {}
            ),
        }
    )
    return CaseState(
        raw_input=RawInput(),
        facts=saved.facts,
        jurisdiction=location or initial_case(saved.facts).jurisdiction,
        deadline_inputs=timing,
    )


def initial_case(facts: NoticeFacts, *, deadline_inputs: DeadlineInputs | None = None) -> CaseState:
    """Resolve a location locally; defer uncertain locations to the fact gate."""
    try:
        location = resolve_address(facts.property_address or "")
    except ValueError:
        location = Jurisdiction(state="ZZ", confidence=0, local_rules_flags=["CONFIRM_LOCATION"])
    return CaseState(
        raw_input=RawInput(),
        facts=facts,
        jurisdiction=location,
        deadline_inputs=deadline_inputs or DeadlineInputs(),
    )


def offline_case(scenario: str) -> CaseState:
    """Replay bundled extracted facts without a provider or telemetry call."""
    facts = NoticeFacts.model_validate_json(
        (ROOT / "app" / "demo_data" / "facts.json").read_text(encoding="utf-8")
    )
    return CaseState(raw_input=RawInput.model_validate({"scenario": scenario}), facts=facts)


def stream_run(
    graph: Any,
    value: Any,
    config: dict[str, Any],
    completed: set[str],
    on_node: Callable[[str], None],
) -> None:
    """Consume actual LangGraph node updates; never forward state values to progress UI."""
    from langsmith import tracing_context

    # Disable automatic state tracing regardless of the shell's LangSmith settings.
    # Explicit aggregate-only completion tracing is controlled elsewhere.
    with tracing_context(enabled=False):
        for event in graph.stream(value, config, stream_mode="updates"):
            for node in event:
                if node.startswith("__"):
                    continue
                completed.add(node)
                on_node(node)
