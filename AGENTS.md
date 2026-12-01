# Agent instructions (Codex, Claude Code, and other coding agents)

This file is the single source of truth for AI coding agents working in this repo.
`CLAUDE.md` imports it, so Codex (reads `AGENTS.md`) and Claude Code (reads `CLAUDE.md`) follow the same rules.

## Start of every session
1. Read the root `CONTEXT.md` (current milestone, directory index, done vs planned).
2. Before editing anything in a directory, read that directory's `CONTEXT.md`.
3. Read `docs/ARCHITECTURE.md` and `docs/DECISIONS.md` before design changes.

## Context-saving rule
Every directory contains a `CONTEXT.md`. When you add, remove, rename, or change behavior of anything in a directory, update that directory's `CONTEXT.md` in the same commit:
- Update **Contents** when files are added or removed.
- Add a **Change log** entry (newest first): `YYYY-MM-DD | milestone/branch | what changed and why | files touched`.
- Create a `CONTEXT.md` for every new directory (skip `.git`, `node_modules`, `.next`, `__pycache__`, `.venv`, and other generated folders).
- Keep entries factual and short. Do not describe behavior that is not implemented and tested.
- Never put secrets, `.env` values, or real documents in any file.
Run `python scripts/check_context.py` before committing.

## Project rules
- One branch and one pull request per milestone. Update the README roadmap checkbox when a milestone completes.
- Use synthetic documents only. Never commit `.env`, API keys, or real data.
- Default LLM provider is Ollama (no paid API). Do not create paid cloud resources or enable paid APIs without the owner's approval.
- Add meaningful tests for behavior changes. Do not claim a test, lint, or build passes unless you ran it.
- Backend: `cd backend && ruff check . && pytest -q`. Frontend: `cd frontend && npm run typecheck`.
- Record significant tradeoffs in `docs/DECISIONS.md`.
