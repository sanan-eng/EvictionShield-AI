"""Extract public HTML sections and physical PDF pages without executing content."""

import re
from html.parser import HTMLParser

from core.safety.injection import strip_instructions

_BLOCKS = {"p", "li", "dt", "dd", "div", "section", "br", "tr"}
_SKIP = {"script", "style", "nav", "footer", "aside", "noscript", "form", "svg"}


class Sections(HTMLParser):
    """Collect paragraphs by heading; support expandable question/notice titles."""

    def __init__(self, *, hierarchical: bool = False, main_only: bool = False) -> None:
        super().__init__(convert_charrefs=True)
        self.hierarchical = hierarchical
        self.main_only = main_only
        self.main_depth = 0
        self.section = "Document"
        self.parts: list[str] = []
        self.paragraphs: list[str] = []
        self.rows: list[tuple[str, str]] = []
        self.heading: list[str] | None = None
        self.heading_tag: str | None = None
        self.levels: dict[int, str] = {}
        self.skip = 0

    def _paragraph(self) -> None:
        text = " ".join(" ".join(self.parts).split())
        self.parts = []
        if text and strip_instructions(text) == text:
            self.paragraphs.append(text)

    def flush(self) -> None:
        """Finish the current section."""
        self._paragraph()
        if self.paragraphs:
            self.rows.append((self.section, "\n\n".join(self.paragraphs)))
        self.paragraphs = []

    def _active(self) -> bool:
        return not self.skip and (not self.main_only or self.main_depth > 0)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "main":
            self.main_depth += 1
        if tag in _SKIP:
            self.skip += 1
        if not self._active():
            return
        if self.heading is None and (re.fullmatch(r"h[1-6]", tag) or tag in {"button", "summary"}):
            self.flush()
            self.heading = []
            self.heading_tag = tag
        elif self.heading is None and tag in _BLOCKS:
            self._paragraph()

    def handle_endtag(self, tag: str) -> None:
        if tag in _SKIP:
            self.skip = max(0, self.skip - 1)
            return
        if self._active() and self.heading is not None and tag == self.heading_tag:
            title = " ".join(" ".join(self.heading).split())
            if title and strip_instructions(title) == title:
                level = int(tag[1]) if tag.startswith("h") else 3
                self.levels = {k: v for k, v in self.levels.items() if k < level}
                self.levels[level] = title
                self.section = " > ".join(self.levels.values()) if self.hierarchical else title
            self.heading = None
            self.heading_tag = None
        elif self._active() and self.heading is None and tag in _BLOCKS:
            self._paragraph()
        if tag == "main":
            self.flush()
            self.main_depth = max(0, self.main_depth - 1)

    def handle_data(self, data: str) -> None:
        if self._active():
            (self.heading if self.heading is not None else self.parts).append(data)


def parse(data: bytes, *, hierarchical: bool = False) -> list[tuple[str, str]]:
    """Return clean heading-labeled HTML or physical-page-labeled PDF sections."""
    if data.lstrip().startswith(b"%PDF-"):
        import fitz

        with fitz.open(stream=data, filetype="pdf") as doc:
            if doc.needs_pass or len(doc) > 200:
                raise ValueError("PDF is encrypted or exceeds page budget")
            rows = []
            for i, page in enumerate(doc, 1):
                paragraphs = []
                for block in page.get_text("blocks", sort=True):
                    if len(block) >= 7 and block[6] != 0:
                        continue
                    text = " ".join(str(block[4]).split())
                    if text and text == strip_instructions(text):
                        paragraphs.append(text)
                if paragraphs:
                    rows.append((f"Page {i}", "\n\n".join(paragraphs)))
            return rows
    decoded = data.decode("utf-8", errors="replace")
    if not re.search(r"<(?:!doctype\s+html|html|body|main|h[1-6]|p|div)\b", decoded, re.I):
        raise ValueError("Source is not recognized HTML or PDF")
    parser = Sections(
        hierarchical=hierarchical,
        main_only=bool(re.search(r"<main\b", decoded, re.I)),
    )
    parser.feed(decoded)
    parser.close()
    parser.flush()
    return parser.rows
