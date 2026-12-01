# Repository root
## Purpose
DocMind source, local runtime configuration, and project documentation.
## Contents
- `AGENTS.md`, `CLAUDE.md`: shared coding-agent instructions and Claude Code import.
- `CONTEXT.md`: milestone status and directory index.
- `README.md`: product scope, architecture diagrams, M2 retrieval setup, and roadmap.
- `LICENSE`, `CODE_OF_CONDUCT.md`, `CONTRIBUTING.md`, `SECURITY.md`: rights and community policies.
- `.gitignore`, `.dockerignore`, `.env.example`: ignored files, Docker build exclusions, and configuration template.
- `compose.yaml`: local PostgreSQL, API, worker, Ollama, and frontend services.
- [`.github/CONTEXT.md`](.github/CONTEXT.md): templates and CI.
- [`backend/CONTEXT.md`](backend/CONTEXT.md): Python API, worker, and tests.
- [`frontend/CONTEXT.md`](frontend/CONTEXT.md): Next.js placeholder.
- [`docs/CONTEXT.md`](docs/CONTEXT.md): architecture and decision records.
- [`samples/CONTEXT.md`](samples/CONTEXT.md): synthetic examples.
- [`scripts/CONTEXT.md`](scripts/CONTEXT.md): repository checks.
## Key decisions and conventions
M1 ingestion is merged. M2 retrieval and grounded generation passed CI and a real-model smoke test in PR #4, pending merge to main; M3 UI/auth and M4 evaluation/deployment remain planned. The repository grants no general license; use synthetic data only. Default local generation is Ollama.
## Dependencies
Compose builds `backend/` and `frontend/`; CI and agent checks use `.github/` and `scripts/`.
## Change log
- 2026-12-01 | codex/m2-main-smoke | Recorded real-model smoke result and main-merge status | README.md
- 2026-12-01 | codex/m2-main-smoke | Carried M2 and its checked roadmap entry onto a branch from current main | README.md
- 2026-12-01 | m2-retrieval | Marked M2 complete after CI and recorded verification limits | README.md
- 2026-12-01 | m2-retrieval | Documented retrieval defaults and SSE ask flow | README.md, .env.example
- 2026-12-01 | main/phase2 | Added per-directory context index and milestone status | CONTEXT.md
- 2026-12-01 | main/phase1 | Added shared agent instructions and context convention | AGENTS.md, CLAUDE.md, CONTRIBUTING.md
- 2026-11-30 | m1-ingestion | Marked M1 complete after CI verification | README.md
- 2026-11-30 | m1-ingestion | Added Compose runtime and ingestion setup | compose.yaml, .env.example, .dockerignore, README.md
