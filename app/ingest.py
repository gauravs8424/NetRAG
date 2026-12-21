"""Document parsing and structure-aware chunking."""

from dataclasses import dataclass
import hashlib
import re
from pathlib import Path


MAX_UPLOAD_BYTES = 20 * 1024 * 1024
SUPPORTED_SUFFIXES = {".pdf", ".md", ".markdown", ".txt"}
CHUNK_CHARS = 1500
CHUNK_OVERLAP = 220


@dataclass
class Chunk:
    content: str
    section: str
    page: int | None = None


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def parse_document(filename: str, data: bytes) -> list[Chunk]:
    suffix = Path(filename).suffix.lower()
    if suffix not in SUPPORTED_SUFFIXES:
        raise ValueError("Supported formats are PDF, Markdown, and plain text.")
    if len(data) > MAX_UPLOAD_BYTES:
        raise ValueError("Files must be 20 MB or smaller.")

    if suffix == ".pdf":
        try:
            from pypdf import PdfReader
            import io
            reader = PdfReader(io.BytesIO(data))
            pages = [(i + 1, page.extract_text() or "") for i, page in enumerate(reader.pages)]
        except Exception as exc:
            raise ValueError(f"Could not read this PDF: {exc}") from exc
        result = []
        for page_number, text in pages:
            result.extend(_split_sections(text, default_section=f"Page {page_number}", page=page_number))
        chunks = result
    else:
        text = data.decode("utf-8-sig", errors="replace")
        chunks = _split_sections(text)

    chunks = [c for c in chunks if len(c.content.strip()) >= 30]
    if not chunks:
        raise ValueError("No usable text was found. Scanned PDFs need OCR before upload.")
    return chunks


def _split_sections(text: str, default_section: str = "Document", page: int | None = None) -> list[Chunk]:
    """Use Markdown headings as boundaries, then split oversized sections by paragraphs."""
    sections: list[tuple[str, list[str]]] = []
    title, lines = default_section, []
    for line in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        heading = re.match(r"^\s{0,3}(#{1,6})\s+(.+?)\s*#*\s*$", line)
        if heading:
            if lines:
                sections.append((title, lines))
            title, lines = heading.group(2).strip(), []
        else:
            lines.append(line)
    if lines:
        sections.append((title, lines))

    output: list[Chunk] = []
    for section, section_lines in sections:
        text = "\n".join(section_lines).strip()
        if not text:
            continue
        paragraphs = re.split(r"\n\s*\n", text)
        buffer = ""
        for paragraph in paragraphs:
            paragraph = paragraph.strip()
            if not paragraph:
                continue
            if len(paragraph) > CHUNK_CHARS:
                if buffer:
                    output.append(Chunk(buffer.strip(), section, page))
                    buffer = ""
                start = 0
                while start < len(paragraph):
                    end = min(start + CHUNK_CHARS, len(paragraph))
                    output.append(Chunk(paragraph[start:end].strip(), section, page))
                    if end == len(paragraph):
                        break
                    start = max(start + 1, end - CHUNK_OVERLAP)
            elif len(buffer) + len(paragraph) + 2 <= CHUNK_CHARS:
                buffer = f"{buffer}\n\n{paragraph}" if buffer else paragraph
            else:
                output.append(Chunk(buffer.strip(), section, page))
                overlap = buffer[-CHUNK_OVERLAP:] if len(buffer) > CHUNK_OVERLAP else buffer
                buffer = f"{overlap}\n\n{paragraph}"
        if buffer:
            output.append(Chunk(buffer.strip(), section, page))
    return output
