# backend/tests/
## Purpose
Unit and PostgreSQL integration tests for ingestion, retrieval, and access control.
## Contents
- `test_parsing.py`: TXT/DOCX/PDF extraction, tables, locators, and OCR.
- `test_chunking.py`: token windows, overlap, and metadata boundaries.
- `test_summary.py`: long-document reduction and vector validation.
- `test_ingestion.py`: API upload, deduplication, indexing, and PostgreSQL indexes.
- `test_retrieval.py`: ranking stages, SQL filter, citations, and ask stream with model doubles.
- `test_auth.py`: login, logout, admin gate, overlapping grants, and SQL read filtering.
- `test_evaluation.py`: dataset labels, retrieval metrics, review scoring, and corpus indexing.
## Key decisions and conventions
Integration tests use `TEST_DATABASE_URL`; model doubles avoid downloads and paid APIs. OCR tests need Tesseract.
## Dependencies
Imports `docmind/`; CI provides PostgreSQL with pgvector and Tesseract.
## Change log
- 2026-12-31 | codex/m4-evaluation-deployment | Verified reranker default and explicit opt-in | test_retrieval.py
- 2026-12-31 | codex/m4-evaluation-deployment | Added regression for relevance surviving date boost | test_retrieval.py
- 2026-12-31 | codex/m4-evaluation-deployment | Corrected evaluation test imports after CI lint | test_evaluation.py
- 2026-12-31 | codex/m4-evaluation-deployment | Added evaluation metric and corpus tests | test_evaluation.py
- 2026-12-11 | codex/m3-auth-ui | Added auth and permission integration tests; authenticated existing API tests | test_auth.py, test_ingestion.py, test_retrieval.py
- 2026-12-01 | m2-retrieval | Added retrieval, SQL filter, citation, and SSE tests | test_retrieval.py
- 2026-12-01 | main/phase2 | Documented test scope | CONTEXT.md
- 2026-11-30 | m1-ingestion | Added PDF section and DOCX table coverage | test_parsing.py
- 2026-11-30 | m1-ingestion | Added ingestion, parsing, chunking, and summary tests | test_ingestion.py, test_parsing.py, test_chunking.py, test_summary.py
