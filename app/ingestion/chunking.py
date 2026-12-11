"""Structure-aware chunking: recursive splitting on paragraph/sentence boundaries, page numbers and
section headings preserved as metadata, heading prepended to each chunk for retrieval context."""
import re
from dataclasses import dataclass

from langchain_text_splitters import RecursiveCharacterTextSplitter

from .loaders import Page

_HEADING = re.compile(r"^(?:#{1,4}\s+.+|(?:\d+(?:\.\d+)*[.)]?|[A-Z]\.)\s+\S.{0,70}|[A-ZÀ-Ý][^\n.;:!?]{2,70})$")


@dataclass
class Chunk:
    text: str
    page: int | None
    index: int
    section: str


def _headings(text: str) -> list[tuple[int, str]]:
    out, pos = [], 0
    lines = text.split("\n")
    for i, line in enumerate(lines):
        s = line.strip()
        nxt = next((l.strip() for l in lines[i + 1:] if l.strip()), "")
        # a heading is short, has no sentence punctuation, and is followed by body text
        if s and len(s) <= 80 and _HEADING.match(s) and nxt and not s.endswith(","):
            out.append((pos, s.lstrip("# ").strip()))
        pos += len(line) + 1
    return out


def chunk_pages(pages: list[Page], size: int = 900, overlap: int = 150) -> list[Chunk]:
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=size, chunk_overlap=min(overlap, size // 2), add_start_index=True,
        separators=[r"\n\n", r"\n", r"(?<=[.!?]) ", " ", ""], is_separator_regex=True, keep_separator="end",
    )
    chunks: list[Chunk] = []
    for page in pages:
        heads = _headings(page.text)
        for doc in splitter.create_documents([page.text]):
            body = doc.page_content.strip()
            if len(body) < 20:
                continue
            start = doc.metadata.get("start_index", 0)
            section = next((h for p, h in reversed(heads) if p <= start), "")
            text = body if (not section or body.startswith(section)) else f"{section}\n{body}"
            chunks.append(Chunk(text=text, page=page.page, index=len(chunks), section=section))
    return chunks
