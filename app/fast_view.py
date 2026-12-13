"""Streamlit-only preview and approval gate for privacy-aware fast extraction."""

import json
from collections.abc import Callable
from hashlib import sha256

import streamlit as st

from app.workspace import fast_gateway, prepare_fast_input
from core.safety.fast_preview import PreparedFastNotice


def _input_key(data: bytes, suffix: str, model: str, extra: tuple[str, ...]) -> str:
    """Invalidate stale previews on any source, model or extra-mask change."""
    metadata = json.dumps([suffix, model, extra], ensure_ascii=False)
    return sha256(data + b"\x00" + metadata.encode("utf-8")).hexdigest()


def clear_fast_preview() -> None:
    """Drop the in-memory original and restoration map."""
    st.session_state.pop("fast_prepared", None)
    st.session_state.pop("fast_input_key", None)


def fast_review_controls(
    data: bytes | None,
    suffix: str,
    *,
    on_approve: Callable[[PreparedFastNotice, str], None],
) -> None:
    """Prepare and display exact masked content, then allow its explicit submission."""
    st.warning(
        "Fast mode sends a minimized, masked notice to Groq after your approval. "
        "Original files and the restoration map stay local. Masking is not guaranteed "
        "anonymization; the approved text leaves this device and provider handling is "
        "outside our control. Use My notice · private if you are unsure."
    )
    if data is None:
        clear_fast_preview()
        st.info("Add a notice to prepare the local preview.")
        return
    try:
        gateway = fast_gateway()
        model = gateway.providers[0].model
    except Exception:
        clear_fast_preview()
        st.error(
            "Fast mode needs a configured Groq model and API key. Private mode remains available."
        )
        return

    st.text(f"Destination: Groq · configured model: {model}")
    with st.expander("Mask additional sensitive text (optional)"):
        extra_text = st.text_area(
            "Exact phrases to mask, one per line",
            help="These values are used only on this computer. Rebuild the preview after editing.",
            key="fast_extra_masks",
            max_chars=10_000,
        )
    extra = tuple(line.strip() for line in extra_text.splitlines() if line.strip())
    key = _input_key(data, suffix, model, extra)
    if st.session_state.get("fast_input_key") != key:
        clear_fast_preview()

    if st.button("Prepare masked preview", type="primary", use_container_width=True):
        clear_fast_preview()
        with st.spinner("Reading and masking the notice locally…"):
            try:
                prepared = prepare_fast_input(data, suffix, model, additional=extra)
            except Exception:
                st.error(
                    "Could not prepare the masked notice. Check the file, OCR setup, and extra "
                    "phrases. Long or unreadable notices must use private mode. Nothing was sent."
                )
            else:
                st.session_state.fast_prepared = prepared
                st.session_state.fast_input_key = key

    prepared = st.session_state.get("fast_prepared")
    if not isinstance(prepared, PreparedFastNotice):
        return
    st.subheader("Review before sending")
    st.caption(
        "This is the entire notice content Groq would receive, plus fixed extraction "
        "instructions and schema. Generic notice words remain; other text and values "
        "are replaced with tokens. Local code restores and validates known facts."
    )
    fingerprint = prepared.fingerprint
    st.markdown("**Exact masked notice content**")
    with st.container(height=320, border=True):
        st.code(prepared.preview, language=None, wrap_lines=True)
    st.caption(
        "Read every line. If any private detail remains, add it to the masks and prepare "
        "again, or choose private mode. No automatic transfer occurs."
    )
    approved = st.checkbox(
        "I reviewed this exact masked content and consent to send it to Groq.",
        key=f"fast_consent_{fingerprint}",
    )
    left, right = st.columns(2)
    if (
        left.button(
            "Send approved preview to Groq",
            type="primary",
            disabled=not approved,
            use_container_width=True,
        )
        and approved
    ):
        # Consume this preview before starting inference. Retries in the gateway use
        # only the same approved content; a new UI attempt needs a new review.
        clear_fast_preview()
        on_approve(prepared, fingerprint)
    if right.button("Discard preview", use_container_width=True):
        clear_fast_preview()
        st.rerun()
