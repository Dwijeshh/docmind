"""Heading- and page-aware token windows with overlap."""

from dataclasses import dataclass
from typing import Protocol

from docmind.parsing import TextBlock


class Tokenizer(Protocol):
    def encode(self, text: str, *, add_special_tokens: bool = False) -> list[int]: ...

    def decode(self, tokens: list[int], *, skip_special_tokens: bool = True) -> str: ...


@dataclass(frozen=True)
class ChunkDraft:
    content: str
    token_count: int
    page_number: int | None
    section: str | None
    locator: str


def make_chunks(blocks: list[TextBlock], tokenizer: Tokenizer, *, size: int = 400,
                overlap: int = 60) -> list[ChunkDraft]:
    if not 300 <= size <= 500 or not 0 <= overlap < size:
        raise ValueError("Invalid chunk size or overlap")
    groups: list[list[TextBlock]] = []
    for block in blocks:
        if not block.text.strip():
            continue
        if not groups or (groups[-1][0].page_number, groups[-1][0].section) != (
            block.page_number, block.section
        ):
            groups.append([])
        groups[-1].append(block)

    chunks: list[ChunkDraft] = []
    for group in groups:
        text = "\n\n".join(block.text for block in group)
        tokens = tokenizer.encode(text, add_special_tokens=False)
        for start in range(0, len(tokens), size - overlap):
            window = tokens[start:start + size]
            content = tokenizer.decode(window, skip_special_tokens=True).strip()
            if content:
                locator = group[0].locator
                if len(group) > 1:
                    locator += f" to {group[-1].locator}"
                chunks.append(ChunkDraft(content, len(window), group[0].page_number,
                                         group[0].section, locator))
            if start + size >= len(tokens):
                break
    return chunks
