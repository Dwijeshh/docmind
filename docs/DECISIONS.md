# Decision log

Record new decisions with the date, reason, alternatives, and consequences. Revisit entries when implementation or evaluation evidence changes.

## 2026-12-31 — Disable reranking in local demo defaults

- **Decision:** Default `RERANKING_ENABLED` to false while retaining the switch and cross-encoder implementation.
- **Reason:** In the corrected 50-question BGE run, reranking reduced Recall@6 from 0.990 to 0.970 and MRR@6 from 0.885 to 0.835; it also adds a model load and inference pass.
- **Consequence:** The default local path uses the other retrieval stages and remains cheaper to run. Revisit the switch on a larger, held-out corpus; these small-set scores are not a production recommendation. [Measured results](EVALUATION_RESULTS.md).

## 2026-12-31 — Bound recency to retrieval score

- **Decision:** Change the date adjustment from an absolute 0.02 addition to a maximum 2% multiplier of the fused retrieval score.
- **Reason:** On the first ten-document, 50-question BGE run, the absolute boost reduced Recall@6 from 0.99 without recency to 0.52 with recency. RRF scores were small enough that date dominated relevance.
- **Consequence:** Re-run the benchmark and compare a reranking configuration without recency. This is a correction to the scoring scale, not a claim that 2% is optimal on larger collections. [Initial CI report](https://github.com/Dwijeshh/docmind/actions/runs/53000971956).

## 2026-12-31 — M4 fixed synthetic retrieval set

- **Decision:** Use ten fictional dated policy documents with authored summaries and 50 passage-labeled questions. Compare cumulative retrieval stages against a vector baseline; score Recall@k and MRR@k by question type.
- **Reason:** Fixed text, summaries, and locators make stage changes reviewable without summary-generation variance or paid model calls.
- **Alternative:** A larger automatically generated corpus could exercise scale but would need separate relevance labeling.
- **Consequence:** Results describe this small diagnostic set only. Query expansion and answer generation require an explicit local Ollama run; correctness and faithfulness require documented human judgments.

## 2026-12-31 — AWS as a guide, not a deployment

- **Decision:** Document an ECS/RDS/EFS/Ollama mapping and release checks without provisioning resources.
- **Reason:** The owner has not approved paid cloud resources; the local account and storage design need production review.
- **Consequence:** Costs are described as inputs to a region-specific estimate. A real deployment remains a separate decision.

## 2026-12-11 — M3 local accounts and admin-only ingestion

- **Decision:** Use local username/password accounts for the demo. Bootstrap an administrator interactively, store salted scrypt password hashes, and use revocable eight-hour database sessions. The browser holds its token in an HttpOnly same-origin cookie.
- **Reason:** The demo has no identity provider, and the owner selected local accounts. Administrator-only uploads keep document ingestion and grant assignment under one trusted role.
- **Alternative:** External identity providers would require separate configuration and operational dependencies.
- **Consequence:** Administrators create users, roles, and document grants. Existing documents have no non-admin access until granted. A production identity review remains future work.

## 2026-12-11 — M3 SQL access predicate on every read

- **Decision:** Apply user-role/document-role grants in SQL for document listing, detail, chunks, summary search, vector search, and lexical search; pass the authenticated user ID into the ask pipeline.
- **Reason:** This keeps inaccessible rows out of prompts, source events, and top-k ranking.
- **Consequence:** Grant changes take effect on the next request; permission integration tests cover overlapping roles and private documents.

## 2026-11-07 — Documentation before implementation

- **Decision:** Establish the product requirements, architecture, and measurement plan before writing runtime code.
- **Reason:** The project is a portfolio piece where explainable tradeoffs and measured results matter more than feature count.
- **Consequence:** Roadmap items and evaluation values remain unchecked or TBD until implemented and measured.

## 2026-11-07 — PostgreSQL for metadata and retrieval

- **Decision:** Plan PostgreSQL with pgvector for embeddings and `tsvector` for lexical search.
- **Reason:** One transactional store can keep permissions, metadata, and search rows consistent.
- **Alternative:** A separate vector service and search engine may scale differently but adds operational complexity.
- **Consequence:** HNSW index tuning, vector-model compatibility, and SQL access predicates require careful tests.

## 2026-11-07 — Summary-first retrieval with fallback

- **Decision:** Store embedded document summaries separately and make summary search configurable.
- **Reason:** Broad questions may need document-level context before passage ranking.
- **Alternative:** Search every chunk directly.
- **Consequence:** Summary gating must be evaluated for missed specific facts; a fallback path is required.

## 2026-11-07 — Query-level permission enforcement

- **Decision:** Apply user and role grants in the retrieval SQL for summaries and chunks.
- **Reason:** Unauthorized passages must never reach ranking, prompts, or source panels.
- **Alternative:** Filtering retrieved rows afterward could both leak data and reduce recall.
- **Consequence:** Permission tests must include users with overlapping roles and duplicate content.

## 2026-11-07 — Provider and embedding abstractions

- **Decision:** Plan interfaces for the LLM provider and embedder, with Claude/Ollama and BGE-small as initial implementations/defaults.
- **Reason:** Local development should be possible without a paid API, and model choices should be measurable.
- **Consequence:** Store model identifiers and versions with derived data; reindex when embedding models change.

## 2026-11-07 — Evidence-first answers

- **Decision:** Require passage-backed citations and a consistent not-found response; display both sides of conflicts with dates.
- **Reason:** A fluent unsupported answer is a failure for document QA.
- **Consequence:** Citation identifiers need server-side validation, and streaming must not expose unchecked citations.

## 2026-11-07 — Reserve rights to future project versions

- **Decision:** Replace the MIT grant with an explicit all-rights-reserved notice that grants no license for current project content.
- **Reason:** The owner does not want to permit others to use, modify, or redistribute the project.
- **Consequence:** The public repository remains viewable and forkable under GitHub's terms. The earlier MIT-licensed commit remains in Git history; this change does not erase rights already granted for that version.

## 2026-11-30 — M1 local ingestion boundary

- **Decision:** Use a local-only unauthenticated API for M1, with a database-backed polling worker and persistent upload volume. Reserve permission tables now, then enforce access in M3.
- **Reason:** M1 can run and be tested independently while the auth design is completed in M3.
- **Consequence:** Only synthetic documents should be used until query-level permissions are implemented. API and database ports bind to localhost in Compose.

## 2026-11-30 — Fixed 384-dimensional BGE index

- **Decision:** Start with BAAI/bge-small-en-v1.5 and 384-dimensional pgvector columns, HNSW indexes, and model identifiers on every vector. Keep embedding behind an interface.
- **Reason:** A fixed dimension makes the first schema and index straightforward and matches the selected model.
- **Consequence:** Switching to a model with another dimension requires a migration and full reindex.

## 2026-11-30 — Document summary reduction

- **Decision:** Summarize long documents in several passes through the configured LLM provider, then embed the final 3–5 sentence summary in a separate table.
- **Reason:** A single prompt cannot reliably include all text from a large document.
- **Consequence:** Very long documents require more local inference time or paid API calls if Claude is explicitly selected; reduction can lose details and will be evaluated later.

## 2026-12-01 — M2 citation validation before streaming

- **Decision:** Buffer model output, validate all cited source IDs, then stream structured source and answer events.
- **Reason:** Invalid citations must not be sent before the server can check them.
- **Alternative:** Token streaming has lower latency but can expose unchecked citation markup.
- **Consequence:** Time to first answer text includes model generation; validation checks source IDs and citation presence, not semantic faithfulness.

## 2026-12-01 — M2 retrieval gate and ranking

- **Decision:** Use a configurable 0.45 cosine-similarity threshold or a full-text hit for evidence, RRF (`k=60`), a two-passage per-document cap, and a maximum 0.02 recency boost.
- **Reason:** These simple, inspectable defaults support stage comparisons without treating recency as authority.
- **Consequence:** Threshold and ranking parameters need M4 evaluation; metadata dates receive a smaller boost and missing dates none.
