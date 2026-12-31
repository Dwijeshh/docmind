# backend/docmind/
## Purpose
FastAPI ingestion API, document processing, models, and PostgreSQL storage.
## Contents
- `__init__.py`: package marker.
- `api.py`: authenticated upload, document, grants, admin, health, and SSE ask endpoints.
- `auth.py`: local password hashes, sessions, users, roles, and grants.
- `manage.py`: interactive local administrator bootstrap.
- `config.py`: environment configuration and validation.
- `parsing.py`: PDF, DOCX, TXT extraction, OCR fallback, and locators.
- `chunking.py`: section/page-aware token windows.
- `embeddings.py`: embedder interface and sentence-transformers adapter.
- `llm.py`: Ollama/Claude summary providers and long-document reduction.
- `retrieval.py`: SQL-backed configurable retrieval, RRF, diversity, recency, reranking.
- `answering.py`: evidence gate, source payload, prompt, and citation validation.
- `pipeline.py`: one document indexing job with injectable dependencies.
- `worker.py`: polling worker entry point.
- `db.py`: upload persistence, job state, and index writes.
- `evaluation.py`: synthetic corpus indexing, retrieval comparisons, and human review scoring.
- `schema.sql`: documents, accounts, sessions, grants, chunks, summaries, and indexes.
## Key decisions and conventions
Vectors are fixed at 384 dimensions. Dates keep provenance; DOCX/TXT have no invented page numbers. M3 sessions authenticate local users; SQL filters every read by role grants. Admins can upload and manage access.
## Dependencies
Uses FastAPI, psycopg, pgvector, PyMuPDF, python-docx, Tesseract, and optional model adapters; tested from `backend/tests/`.
## Change log
- 2026-12-31 | codex/m4-evaluation-deployment | Disabled cross encoder in local defaults after measured regression | config.py
- 2026-12-31 | codex/m4-evaluation-deployment | Scaled date boost to retrieval score and separated reranking ablation | retrieval.py, evaluation.py
- 2026-12-31 | codex/m4-evaluation-deployment | Added labeled retrieval and answer review harness | evaluation.py
- 2026-12-11 | codex/m3-auth-ui | Corrected API and auth module imports after CI lint | api.py, auth.py, db.py
- 2026-12-11 | codex/m3-auth-ui | Added local accounts, revocable sessions, role grants, and SQL access checks | auth.py, manage.py, api.py, db.py, retrieval.py, schema.sql
- 2026-12-01 | m2-retrieval | Added configurable retrieval and grounded SSE answers | api.py, config.py, llm.py, retrieval.py, answering.py
- 2026-12-01 | main/phase2 | Documented package contents and constraints | CONTEXT.md
- 2026-11-30 | m1-ingestion | Preserved PDF sections across pages and DOCX table order | parsing.py
- 2026-11-30 | m1-ingestion | Fixed API lint after dependency split | api.py
- 2026-11-30 | m1-ingestion | Added ingestion API, worker, parser, summary, embeddings, and schema | __init__.py, api.py, chunking.py, config.py, db.py, embeddings.py, llm.py, parsing.py, pipeline.py, schema.sql, worker.py
