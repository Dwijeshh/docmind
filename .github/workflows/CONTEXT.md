# .github/workflows/
## Purpose
Continuous integration for code, Compose, container startup, and context files.
## Contents
- `ci.yml`: Python tests/lint, Next.js checks/build, Compose validation, container and real-model smoke, and context check.
## Key decisions and conventions
The backend job uses pgvector PostgreSQL and Tesseract. PR context checks compare changed directories against the base branch. The M4 branch runs a real local-model retrieval benchmark in the container smoke job and uploads its JSON report.
## Dependencies
GitHub Actions runs this workflow; it reads `backend/`, `frontend/`, `compose.yaml`, and `scripts/check_context.py`.
## Change log
- 2026-12-31 | codex/m4-evaluation-deployment | Added branch-scoped real-model retrieval report | ci.yml
- 2026-12-01 | codex/m2-main-smoke | Added branch-scoped local-model smoke job | ci.yml
- 2026-12-01 | main/phase2 | Documented CI configuration | CONTEXT.md
- 2026-12-01 | main/phase1 | Added context check job | ci.yml
- 2026-11-30 | m1-ingestion | Added frontend/API container smoke and startup retries | ci.yml
- 2026-11-30 | m1-ingestion | Added Python, frontend, and Compose checks | ci.yml
