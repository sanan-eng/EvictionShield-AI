"""Optional encrypted local snapshots, never persisted without explicit consent."""

import os
from pathlib import Path
from uuid import uuid4

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

from core.state import CaseState

MAGIC = b"EvictionShield-Snapshot-v1\x00"
MAX_BYTES = 2_000_000


def _key(password: str, salt: bytes) -> bytes:
    """Derive a fresh key with a memory-hard KDF and a unique salt."""
    if not 12 <= len(password) <= 1024 or not password.strip():
        raise ValueError("Use a passphrase of 12–1024 characters.")
    return Scrypt(salt=salt, length=32, n=2**17, r=8, p=1).derive(password.encode("utf-8"))


def encrypt_case(case: CaseState, password: str) -> bytes:
    """Serialize only in memory; authenticate the versioned envelope."""
    raw = case.model_dump_json().encode("utf-8")
    if len(raw) > MAX_BYTES:
        raise ValueError("Snapshot exceeds size limit.")
    salt, nonce = os.urandom(16), os.urandom(12)
    return MAGIC + salt + nonce + AESGCM(_key(password, salt)).encrypt(nonce, raw, MAGIC)


def decrypt_case(data: bytes, password: str) -> CaseState:
    """Open an authenticated snapshot; refuse corrupt, oversized or legacy plaintext files."""
    if not data.startswith(MAGIC) or not len(MAGIC) + 44 <= len(data) <= MAX_BYTES + 100:
        raise ValueError("Invalid encrypted snapshot.")
    offset = len(MAGIC)
    salt, nonce = data[offset : offset + 16], data[offset + 16 : offset + 28]
    try:
        raw = AESGCM(_key(password, salt)).decrypt(nonce, data[offset + 28 :], MAGIC)
        return CaseState.model_validate_json(raw)
    except (InvalidTag, ValueError):
        raise ValueError("Incorrect passphrase or invalid encrypted snapshot.") from None


def save_case(case: CaseState, directory: Path, password: str) -> Path:
    """Save only encrypted bytes, creating a unique file with restricted permissions."""
    encrypted = encrypt_case(case, password)
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    path = directory / (uuid4().hex + ".eshield")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(encrypted)
            stream.flush()
            os.fsync(stream.fileno())
    except OSError:
        path.unlink(missing_ok=True)
        raise
    return path


def delete_case(path: Path) -> None:
    """Delete only the selected local snapshot (not a secure-erasure guarantee)."""
    path.unlink(missing_ok=True)
