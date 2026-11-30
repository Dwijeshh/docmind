"""Extract text and reliable source locators from supported file types."""

import re
from dataclasses import dataclass
from datetime import date
from io import BytesIO

import pymupdf
from docx import Document
from docx.table import Table


@dataclass(frozen=True)
class TextBlock:
    text: str
    page_number: int | None
    section: str | None
    locator: str


@dataclass(frozen=True)
class ParsedDocument:
    blocks: list[TextBlock]
    document_date: date | None
    date_source: str | None


def _pdf_date(raw: str | None) -> date | None:
    if not raw:
        return None
    match = re.match(r"(?:D:)?(\d{4})(\d{2})(\d{2})", raw)
    if not match:
        return None
    try:
        return date(*(int(part) for part in match.groups()))
    except ValueError:
        return None


def _heading(line: str) -> str | None:
    candidate = line.strip()
    if not candidate or len(candidate) > 100:
        return None
    if candidate.startswith("#"):
        return candidate.lstrip("# ").strip() or None
    if candidate.endswith(":") and len(candidate.split()) <= 10:
        return candidate[:-1].strip()
    if len(candidate.split()) <= 10 and candidate.isupper() and any(c.isalpha() for c in candidate):
        return candidate
    return None


def _blocks_from_lines(lines: list[str], page: int | None, prefix: str,
                       initial_section: str | None = None) -> list[TextBlock]:
    blocks: list[TextBlock] = []
    section = initial_section
    body: list[str] = []
    start = 1

    def flush(end: int) -> None:
        nonlocal body
        content = "\n".join(body).strip()
        if content:
            blocks.append(TextBlock(content, page, section, f"{prefix} lines {start}-{end}"))
        body = []

    for number, line in enumerate(lines, 1):
        title = _heading(line)
        if title:
            flush(number - 1)
            section = title
            start = number
            body = [line.strip()]
        elif line.strip():
            if not body:
                start = number
            body.append(line.strip())
        elif body:
            flush(number - 1)
    flush(len(lines))
    return blocks


def parse_document(content: bytes, file_type: str, *, ocr_language: str = "eng",
                   ocr_min_chars: int = 40) -> ParsedDocument:
    if file_type == "pdf":
        with pymupdf.open(stream=content, filetype="pdf") as document:
            blocks: list[TextBlock] = []
            current_section: str | None = None
            for page_index, page in enumerate(document):
                text = page.get_text("text")
                if len(text.strip()) < ocr_min_chars:
                    text_page = page.get_textpage_ocr(language=ocr_language, dpi=200, full=True)
                    text = page.get_text("text", textpage=text_page)
                page_blocks = _blocks_from_lines(text.splitlines(), page_index + 1,
                                                 f"page {page_index + 1}", current_section)
                blocks.extend(page_blocks)
                if page_blocks:
                    current_section = page_blocks[-1].section
            created = _pdf_date((document.metadata or {}).get("creationDate"))
            return ParsedDocument(blocks, created, "pdf_metadata" if created else None)

    if file_type == "docx":
        document = Document(BytesIO(content))
        blocks = []
        section: str | None = None
        paragraph_number = 0
        table_number = 0
        for item in document.iter_inner_content():
            if isinstance(item, Table):
                table_number += 1
                for row_number, row in enumerate(item.rows, 1):
                    cells = [cell.text.strip() for cell in row.cells]
                    if any(cells):
                        blocks.append(TextBlock(" | ".join(cells), None, section,
                                                f"table {table_number} row {row_number}"))
                continue
            paragraph_number += 1
            paragraph = item
            text = paragraph.text.strip()
            if not text:
                continue
            style_name = paragraph.style.name if paragraph.style else ""
            if style_name.startswith("Heading"):
                section = text
                blocks.append(TextBlock(text, None, section, f"paragraph {paragraph_number}"))
                continue
            blocks.append(TextBlock(text, None, section, f"paragraph {paragraph_number}"))
        created = document.core_properties.created
        return ParsedDocument(blocks, created.date() if created else None,
                              "docx_metadata" if created else None)

    if file_type == "txt":
        text = content.decode("utf-8-sig")
        return ParsedDocument(_blocks_from_lines(text.splitlines(), None, "text"), None, None)

    raise ValueError(f"Unsupported file type: {file_type}")
