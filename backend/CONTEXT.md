# backend/
## Purpose
Python package, container image, and tests for the API and ingestion worker.
## Contents
- `Dockerfile`: Python runtime with CPU PyTorch and Tesseract.
- `pyproject.toml`: dependencies, optional ML/test extras, Ruff and pytest settings.
- `docmind/`: application package; see [context](docmind/CONTEXT.md).
- `tests/`: automated tests; see [context](tests/CONTEXT.md).
## Key decisions and conventions
CI installs test dependencies without model downloads. The runtime image installs ML dependencies for local inference.
## Dependencies
Compose builds this directory; CI installs it and runs Ruff and pytest.
## Change log
- 2026-12-01 | main/phase2 | Documented backend layout | CONTEXT.md
- 2026-11-30 | m1-ingestion | Split runtime ML dependencies from CI test dependencies | Dockerfile, pyproject.toml
- 2026-11-30 | m1-ingestion | Added Python package and container image | Dockerfile, pyproject.toml
