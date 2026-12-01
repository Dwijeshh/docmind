# scripts/
## Purpose
Repository maintenance checks.
## Contents
- `check_context.py`: verifies context-file presence and changed-directory updates.
- `real_model_smoke.py`: uploads fictional policies and validates actual local-model answers in CI.
## Key decisions and conventions
The base-ref mode compares against the merge base; CI runs it for pull requests.
## Dependencies
Uses Python standard library and Git; CI invokes it from the repository root.
## Change log
- 2026-12-01 | codex/m2-main-smoke | Added real-model upload and answer smoke assertions | real_model_smoke.py
- 2026-12-01 | main/phase2 | Documented script directory | CONTEXT.md
- 2026-12-01 | main/phase1 | Added context convention checker | check_context.py
