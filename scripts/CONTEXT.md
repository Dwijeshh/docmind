# scripts/
## Purpose
Repository maintenance checks.
## Contents
- `check_context.py`: verifies context-file presence and changed-directory updates.
## Key decisions and conventions
The base-ref mode compares against the merge base; CI runs it for pull requests.
## Dependencies
Uses Python standard library and Git; CI invokes it from the repository root.
## Change log
- 2026-12-01 | main/phase2 | Documented script directory | CONTEXT.md
- 2026-12-01 | main/phase1 | Added context convention checker | check_context.py
