# backend/tests/
## Purpose
Unit and PostgreSQL integration tests for M1 ingestion.
## Contents
- `test_parsing.py`: TXT/DOCX/PDF extraction, tables, locators, and OCR.
- `test_chunking.py`: token windows, overlap, and metadata boundaries.
- `test_summary.py`: long-document reduction and vector validation.
- `test_ingestion.py`: API upload, deduplication, indexing, and PostgreSQL indexes.
- `test_retrieval.py`: ranking stages, SQL filter, citations, and ask stream with model doubles.
## Key decisions and conventions
Integration tests use `TEST_DATABASE_URL`; model doubles avoid downloads and paid APIs. OCR tests need Tesseract.
## Dependencies
Imports `docmind/`; CI provides PostgreSQL with pgvector and Tesseract.
## Change log
- 2026-12-01 | m2-retrieval | Added retrieval, SQL filter, citation, and SSE tests | test_retrieval.py
- 2026-12-01 | main/phase2 | Documented test scope | CONTEXT.md
- 2026-11-30 | m1-ingestion | Added PDF section and DOCX table coverage | test_parsing.py
- 2026-11-30 | m1-ingestion | Added ingestion, parsing, chunking, and summary tests | test_ingestion.py, test_parsing.py, test_chunking.py, test_summary.py
