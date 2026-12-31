# samples/
## Purpose
Small fictional documents for demos and tests.
## Contents
- `leave-policy.txt`: synthetic dated leave policy example.
- `leave-policy-2024.txt`, `leave-policy-2025.txt`: conflicting fictional annual leave rules.
- `questions.txt`: conflict and unanswered demo questions; not evidence for ingestion.
- `evaluation.json`: ten fictional policy documents and 50 source-labeled M4 questions.
## Key decisions and conventions
Never add real documents or private organizational data.
## Dependencies
README uses the sample in upload instructions.
## Change log
- 2026-12-31 | codex/m4-evaluation-deployment | Added fixed fictional retrieval corpus and labels | evaluation.json
- 2026-12-01 | m2-retrieval | Added conflicting dated examples and an unanswered question | leave-policy-2024.txt, leave-policy-2025.txt, questions.txt
- 2026-12-01 | main/phase2 | Documented sample data rule | CONTEXT.md
- 2026-11-30 | m1-ingestion | Added synthetic leave policy | leave-policy.txt
