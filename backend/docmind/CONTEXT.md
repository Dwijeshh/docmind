# backend/docmind/
## Purpose
FastAPI ingestion API, document processing, models, and PostgreSQL storage.
## Contents
- `__init__.py`: package marker.
- `api.py`: upload, document/status/chunk/retry, and health endpoints.
- `config.py`: environment configuration and validation.
- `parsing.py`: PDF, DOCX, TXT extraction, OCR fallback, and locators.
- `chunking.py`: section/page-aware token windows.
- `embeddings.py`: embedder interface and sentence-transformers adapter.
- `llm.py`: Ollama/Claude summary providers and long-document reduction.
- `pipeline.py`: one document indexing job with injectable dependencies.
- `worker.py`: polling worker entry point.
- `db.py`: upload persistence, job state, and index writes.
- `schema.sql`: documents, permissions placeholders, chunks, summaries, and indexes.
## Key decisions and conventions
Vectors are fixed at 384 dimensions. Dates keep provenance; DOCX/TXT have no invented page numbers. M1 endpoints are unauthenticated and local-only.
## Dependencies
Uses FastAPI, psycopg, pgvector, PyMuPDF, python-docx, Tesseract, and optional model adapters; tested from `backend/tests/`.
## Change log
- 2026-12-01 | main/phase2 | Documented package contents and constraints | CONTEXT.md
- 2026-11-30 | m1-ingestion | Preserved PDF sections across pages and DOCX table order | parsing.py
- 2026-11-30 | m1-ingestion | Fixed API lint after dependency split | api.py
- 2026-11-30 | m1-ingestion | Added ingestion API, worker, parser, summary, embeddings, and schema | __init__.py, api.py, chunking.py, config.py, db.py, embeddings.py, llm.py, parsing.py, pipeline.py, schema.sql, worker.py
