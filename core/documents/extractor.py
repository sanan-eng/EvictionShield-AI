"""Bounded, local PDF and image extraction; no network or persistent temporary files."""

import os
import shutil
import subprocess
import time
from io import BytesIO
from pathlib import Path

import fitz
from PIL import Image

MAX_FILE_BYTES = 20 * 1024 * 1024
MAX_PIXELS = 16_000_000
MAX_OCR_PIXELS = 64_000_000
MAX_TEXT_CHARS = 40_000
MAX_OCR_SECONDS = 150


def _check_image(width: int, height: int) -> None:
    if width < 1 or height < 1 or width * height > MAX_PIXELS:
        raise ValueError("Image or rendered page exceeds the 16 megapixel safety limit.")


def ocr(image: Image.Image, *, timeout: float = 45) -> str:
    """Run bounded local OCR with a clear executable diagnostic."""
    _check_image(*image.size)
    cmd = os.getenv("TESSERACT_CMD") or shutil.which("tesseract")
    if not cmd:
        raise RuntimeError("Install Tesseract and set TESSERACT_CMD in .env")
    buffer = BytesIO()
    image.convert("RGB").save(buffer, format="PNG")
    try:
        result = subprocess.run(
            [cmd, "stdin", "stdout"],
            input=buffer.getvalue(),
            capture_output=True,
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired:
        raise ValueError("OCR exceeded its time budget. Try a smaller document.") from None
    if result.returncode or len(result.stdout) > MAX_TEXT_CHARS * 4:
        raise ValueError("OCR failed or exceeded its output budget.")
    return result.stdout.decode("utf-8")


def _bounded_text(value: str) -> str:
    if len(value) > MAX_TEXT_CHARS:
        raise ValueError(
            "Notice text exceeds the processing limit. Split the document or enter facts manually."
        )
    return value


def extract(path: Path) -> str:
    """Reject oversized files before reading them into memory."""
    if path.stat().st_size > MAX_FILE_BYTES:
        raise ValueError("File exceeds 20 MB")
    return extract_bytes(path.read_bytes(), path.suffix)


def extract_bytes(data: bytes, suffix: str) -> str:
    """Apply file, page, pixel, OCR time and extracted-text budgets."""
    if not data or len(data) > MAX_FILE_BYTES:
        raise ValueError("File is empty or exceeds 20 MB")
    suffix = suffix.lower()
    if suffix == ".pdf":
        if not data.lstrip().startswith(b"%PDF-"):
            raise ValueError("Uploaded data is not a PDF.")
        with fitz.open(stream=data, filetype="pdf") as doc:
            if doc.needs_pass or not 1 <= len(doc) <= 30:
                raise ValueError("PDF is encrypted, empty or exceeds 30 pages.")
            pages: list[str] = []
            text_chars = pixels = 0
            started = time.monotonic()
            for page in doc:
                text = page.get_text().strip()
                if len(text) < 20:
                    width, height = int(page.rect.width * 2 + 1), int(page.rect.height * 2 + 1)
                    _check_image(width, height)
                    pixels += width * height
                    remaining = MAX_OCR_SECONDS - (time.monotonic() - started)
                    if pixels > MAX_OCR_PIXELS or remaining <= 0:
                        raise ValueError(
                            "Scanned-document OCR budget exceeded. Split the document."
                        )
                    pix = page.get_pixmap(matrix=fitz.Matrix(2, 2), alpha=False)
                    with Image.open(BytesIO(pix.tobytes("png"))) as image:
                        text = ocr(image, timeout=min(45, remaining))
                text_chars += len(text) + 1
                if text_chars > MAX_TEXT_CHARS:
                    raise ValueError("Notice text exceeds the processing limit.")
                pages.append(text)
            return "\n".join(pages)
    if suffix in {".png", ".jpg", ".jpeg"}:
        with Image.open(BytesIO(data)) as image:
            expected = "PNG" if suffix == ".png" else "JPEG"
            if image.format != expected or getattr(image, "n_frames", 1) != 1:
                raise ValueError("Image format mismatch or multiple frames.")
            _check_image(*image.size)
            return _bounded_text(ocr(image))
    if suffix == ".txt":
        return _bounded_text(data.decode("utf-8-sig"))
    raise ValueError("Unsupported document format")
