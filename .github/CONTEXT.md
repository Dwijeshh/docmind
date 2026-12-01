# .github/
## Purpose
Repository contribution templates and GitHub Actions configuration.
## Contents
- `PULL_REQUEST_TEMPLATE.md`: review checklist and contribution terms.
- `ISSUE_TEMPLATE/`: bug and feature report forms; see [context](ISSUE_TEMPLATE/CONTEXT.md).
- `workflows/`: CI jobs; see [context](workflows/CONTEXT.md).
## Key decisions and conventions
Templates require synthetic examples and respect the all-rights-reserved notice. Pull requests now record context-file updates.
## Dependencies
GitHub renders templates and runs workflows; CI invokes `scripts/check_context.py`.
## Change log
- 2026-12-01 | main/phase2 | Documented GitHub directory | CONTEXT.md
- 2026-12-01 | main/phase1 | Added context checklist | PULL_REQUEST_TEMPLATE.md
