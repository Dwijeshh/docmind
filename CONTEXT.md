# Repository root
## Purpose
DocMind source, local runtime configuration, and project documentation.
## Contents
- `AGENTS.md`, `CLAUDE.md`: shared coding-agent instructions and Claude Code import.
- `CONTEXT.md`: milestone status and directory index.
- `PRODUCT.md`: product goals and M3 demo decisions.
- `README.md`: product scope, architecture diagrams, local setup, and roadmap.
- `LICENSE`, `CODE_OF_CONDUCT.md`, `CONTRIBUTING.md`, `SECURITY.md`: rights and community policies.
- `.gitignore`, `.dockerignore`, `.env.example`: ignored files, Docker build exclusions, and configuration template.
- `compose.yaml`: local PostgreSQL, API, worker, Ollama, and frontend services.
- [`.github/CONTEXT.md`](.github/CONTEXT.md): templates and CI.
- [`backend/CONTEXT.md`](backend/CONTEXT.md): Python API, worker, and tests.
- [`frontend/CONTEXT.md`](frontend/CONTEXT.md): Next.js workspace.
- [`docs/CONTEXT.md`](docs/CONTEXT.md): architecture and decision records.
- [`samples/CONTEXT.md`](samples/CONTEXT.md): synthetic examples.
- [`scripts/CONTEXT.md`](scripts/CONTEXT.md): repository checks.
## Key decisions and conventions
M1 and M2 are merged. M3 local accounts, admin upload, document grants, and workspace UI passed CI on codex/m3-auth-ui and await review; M4 evaluation/deployment remains planned. The repository grants no general license; use synthetic data only. Default local generation is Ollama.
## Dependencies
Compose builds `backend/` and `frontend/`; CI and agent checks use `.github/` and `scripts/`.
## Change log
- 2026-12-11 | codex/m3-auth-ui | Marked M3 complete after CI passed 25 tests and container checks | README.md
- 2026-12-11 | codex/m3-auth-ui | Added M3 auth, permissions, workspace UI, and local demo setup | PRODUCT.md, compose.yaml, README.md, backend/, frontend/, docs/
- 2026-12-01 | codex/m2-main-smoke | Recorded real-model smoke result and main-merge status | README.md
- 2026-12-01 | codex/m2-main-smoke | Carried M2 and its checked roadmap entry onto a branch from current main | README.md
- 2026-12-01 | m2-retrieval | Marked M2 complete after CI and recorded verification limits | README.md
- 2026-12-01 | m2-retrieval | Documented retrieval defaults and SSE ask flow | README.md, .env.example
- 2026-12-01 | main/phase2 | Added per-directory context index and milestone status | CONTEXT.md
- 2026-12-01 | main/phase1 | Added shared agent instructions and context convention | AGENTS.md, CLAUDE.md, CONTRIBUTING.md
- 2026-11-30 | m1-ingestion | Marked M1 complete after CI verification | README.md
- 2026-11-30 | m1-ingestion | Added Compose runtime and ingestion setup | compose.yaml, .env.example, .dockerignore, README.md
