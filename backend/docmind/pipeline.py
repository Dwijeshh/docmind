"""A single idempotent indexing job, with injectable model dependencies."""

import logging
import re
from pathlib import Path

from docmind import db
from docmind.chunking import Tokenizer, make_chunks
from docmind.config import Settings
from docmind.embeddings import Embedder
from docmind.llm import SummaryProvider, summarize_document
from docmind.parsing import parse_document

logger = logging.getLogger(__name__)


def process_document(document: dict, settings: Settings, embedder: Embedder,
                     tokenizer: Tokenizer, provider: SummaryProvider) -> int:
    content = Path(document["storage_path"]).read_bytes()
    parsed = parse_document(content, document["file_type"],
                            ocr_language=settings.ocr_language,
                            ocr_min_chars=settings.ocr_min_chars)
    if not parsed.blocks:
        raise ValueError("No extractable text found")
    chunks = make_chunks(parsed.blocks, tokenizer, size=settings.chunk_tokens,
                         overlap=settings.chunk_overlap_tokens)
    if not chunks:
        raise ValueError("No chunks produced")
    full_text = "\n\n".join(block.text for block in parsed.blocks)
    summary = summarize_document(provider, document["filename"], full_text).strip()
    sentences = [sentence for sentence in re.split(r"(?<=[.!?])\s+", summary) if sentence.strip()]
    if not 3 <= len(sentences) <= 5:
        raise ValueError("Summary provider must return 3 to 5 sentences")
    vectors = embedder.embed([chunk.content for chunk in chunks] + [summary])
    if len(vectors) != len(chunks) + 1:
        raise ValueError("Embedder returned the wrong number of vectors")
    with db.connect(settings.database_url) as connection:
        db.save_index(
            connection, document["id"], document_date=parsed.document_date,
            date_source=parsed.date_source,
            chunks=chunks, chunk_vectors=vectors[:-1], summary=summary,
            summary_vector=vectors[-1], embedding_model=embedder.model_name,
            dimensions=embedder.dimensions, provider_name=provider.provider_name,
            summary_model=provider.model_name,
        )
    return len(chunks)


def run_once(settings: Settings, embedder: Embedder, tokenizer: Tokenizer,
             provider: SummaryProvider) -> bool:
    with db.connect(settings.database_url) as connection:
        document = db.claim_next_document(connection)
    if document is None:
        return False
    try:
        count = process_document(document, settings, embedder, tokenizer, provider)
        logger.info("Indexed document %s into %s chunks", document["id"], count)
    except Exception as error:
        logger.exception("Indexing failed for document %s", document["id"])
        with db.connect(settings.database_url) as connection:
            db.mark_failed(connection, document["id"], error)
    return True
