# docs/
## Purpose
Architecture rationale and dated decision history.
## Contents
- `ARCHITECTURE.md`: service boundaries, ingestion, retrieval, M3 access, and tradeoffs.
- `DECISIONS.md`: dated decisions and their consequences.
- `EVALUATION.md`: labeled corpus, metric definitions, run commands, and answer rubric.
- `EVALUATION_RESULTS.md`: measured 50-question retrieval comparison and limits.
- `AWS_DEPLOYMENT.md`: proposed AWS mapping, prerequisites, and cost worksheet.
## Key decisions and conventions
Distinguish implemented behavior from planned stages; keep evaluation results TBD until measured.
## Dependencies
README links both documents; agents read them before design changes.
## Change log
- 2026-12-31 | codex/m4-evaluation-deployment | Recorded BGE retrieval results and local reranking decision | EVALUATION_RESULTS.md, DECISIONS.md, ARCHITECTURE.md
- 2026-12-31 | codex/m4-evaluation-deployment | Recorded measured recency scale correction | DECISIONS.md
- 2026-12-31 | codex/m4-evaluation-deployment | Documented evaluation protocol and unprovisioned AWS plan | EVALUATION.md, AWS_DEPLOYMENT.md, ARCHITECTURE.md, DECISIONS.md
- 2026-12-11 | codex/m3-auth-ui | Recorded local account and query-permission design | ARCHITECTURE.md, DECISIONS.md
- 2026-12-01 | m2-retrieval | Recorded M2 ranking and citation-stream tradeoffs | ARCHITECTURE.md, DECISIONS.md
- 2026-12-01 | main/phase2 | Documented design records | CONTEXT.md
- 2026-11-30 | m1-ingestion | Recorded ingestion boundary, vector dimension, and summary reduction | ARCHITECTURE.md, DECISIONS.md
