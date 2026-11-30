"""Poll pending ingestion jobs from PostgreSQL."""

import logging
import time

from docmind import db
from docmind.config import Settings
from docmind.embeddings import SentenceTransformerEmbedder, load_tokenizer
from docmind.llm import make_summary_provider
from docmind.pipeline import run_once


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    settings = Settings.from_env()
    db.initialize_schema(settings.database_url)
    embedder = SentenceTransformerEmbedder(settings.embedding_model,
                                           settings.embedding_dimensions)
    tokenizer = load_tokenizer(settings.embedding_model)
    provider = make_summary_provider(settings)
    while True:
        if not run_once(settings, embedder, tokenizer, provider):
            time.sleep(settings.worker_poll_seconds)


if __name__ == "__main__":
    main()
