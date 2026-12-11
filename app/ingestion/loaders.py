"""Document loaders for PDF, TXT and DOCX with text cleaning."""
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path

SUPPORTED_EXTENSIONS = {".pdf", ".txt", ".docx"}


class IngestionError(ValueError):
    """Raised for unreadable / empty / unsupported documents (maps to HTTP 4xx)."""


@dataclass
class Page:
    text: str
    page: int | None  # None for formats without a page concept (TXT, DOCX)


def clean_text(text: str) -> str:
    text = unicodedata.normalize("NFKC", text)
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\u200b\ufeff]", "", text)
    text = re.sub(r"(\w)-\n(\w)", r"\1\2", text)  # re-join words hyphenated at line ends
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t\u00a0]+", " ", text)
    text = re.sub(r" ?\n ?", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _load_pdf(path: Path) -> list[Page]:
    from pypdf import PdfReader
    from pypdf.errors import PdfReadError

    try:
        reader = PdfReader(str(path))
        if reader.is_encrypted:
            raise IngestionError("This PDF is password-protected. Remove the password and upload it again.")
        pages = [Page(clean_text(p.extract_text() or ""), i + 1) for i, p in enumerate(reader.pages)]
    except PdfReadError as e:
        raise IngestionError("This file doesn't look like a valid PDF, or it is damaged.") from e
    return [p for p in pages if p.text]


def _load_docx(path: Path) -> list[Page]:
    from docx import Document
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    try:
        doc = Document(str(path))
    except Exception as e:  # python-docx raises several unrelated types for bad files
        raise IngestionError("This file doesn't look like a valid Word document, or it is damaged.") from e
    blocks: list[str] = []
    for child in doc.element.body.iterchildren():
        if child.tag.endswith("}p"):
            para = Paragraph(child, doc)
            if para.text.strip():
                blocks.append(para.text.strip())
        elif child.tag.endswith("}tbl"):
            rows = [" | ".join(c.text.strip() for c in row.cells) for row in Table(child, doc).rows]
            blocks.append("\n".join(rows))
    return [Page(clean_text("\n\n".join(blocks)), None)]


def _load_txt(path: Path) -> list[Page]:
    raw = path.read_bytes()
    for enc in ("utf-8-sig", "utf-16", "latin-1"):
        try:
            return [Page(clean_text(raw.decode(enc)), None)]
        except UnicodeError:
            continue
    raise IngestionError("This text file could not be read (unsupported encoding).")


def load_document(path: str | Path) -> list[Page]:
    path = Path(path)
    ext = path.suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise IngestionError("Only PDF, DOCX and TXT files are supported.")
    pages = {".pdf": _load_pdf, ".docx": _load_docx, ".txt": _load_txt}[ext](path)
    pages = [p for p in pages if p.text.strip()]
    if not pages:
        raise IngestionError("No readable text found. Scanned documents (images of pages) are not supported yet.")
    return pages
