"""Configurable M2 retrieval with authorization predicates inside every search query."""

from dataclasses import dataclass, replace
from datetime import date
from typing import Protocol
from uuid import UUID

from docmind import db
from docmind.config import Settings
from docmind.embeddings import Embedder


@dataclass(frozen=True)
class Stages:
    query_expansion: bool = True
    summary_search: bool = True
    hybrid_search: bool = True
    diversity: bool = True
    recency_boost: bool = True
    reranking: bool = True

    @classmethod
    def from_settings(cls, settings: Settings) -> "Stages":
        return cls(settings.query_expansion_enabled, settings.summary_search_enabled,
                   settings.hybrid_search_enabled, settings.diversity_enabled,
                   settings.recency_boost_enabled, settings.reranking_enabled)


class QueryExpander(Protocol):
    def expand_queries(self, question: str) -> list[str]: ...


class Reranker(Protocol):
    def score(self, question: str, passages: list[str]) -> list[float]: ...


class CrossEncoderReranker:
    def __init__(self, model_name: str) -> None:
        from sentence_transformers import CrossEncoder

        self.model = CrossEncoder(model_name)

    def score(self, question: str, passages: list[str]) -> list[float]:
        return [float(value) for value in self.model.predict(
            [(question, passage) for passage in passages]
        )]


def search_summaries(connection, vector: str, model: str,
                     allowed_ids: list[UUID] | None, limit: int = 8,
                     user_id: UUID | None = None) -> list[dict]:
    """Apply role grants in SQL; optional ID filter is retained for evaluation tests."""
    return connection.execute(
        f"""SELECT d.id AS document_id, 1 - (s.embedding <=> %s::vector) AS similarity
           FROM document_summaries s JOIN documents d ON d.id = s.document_id
           WHERE d.status = 'ready' AND s.embedding_model = %s
             AND (%s::uuid[] IS NULL OR d.id = ANY(%s::uuid[]))
             AND (%s::uuid IS NULL OR {db.ACCESS_SQL})
           ORDER BY s.embedding <=> %s::vector LIMIT %s""",
        (vector, model, allowed_ids, allowed_ids, user_id, user_id, user_id, vector, limit),
    ).fetchall()


def search_chunks(connection, query: str, vector: str, model: str,
                  allowed_ids: list[UUID] | None, candidate_ids: list[UUID] | None,
                  *, hybrid: bool, limit: int = 30,
                  user_id: UUID | None = None) -> list[list[dict]]:
    cols = """c.id, c.document_id, c.content, c.page_number, c.section, c.locator,
              d.filename, d.file_type, d.document_date, d.date_source"""
    predicate = f"""d.status = 'ready' AND c.embedding_model = %s
        AND (%s::uuid[] IS NULL OR d.id = ANY(%s::uuid[]))
        AND (%s::uuid[] IS NULL OR d.id = ANY(%s::uuid[]))
        AND (%s::uuid IS NULL OR {db.ACCESS_SQL})"""
    args = (model, allowed_ids, allowed_ids, candidate_ids, candidate_ids,
            user_id, user_id, user_id)
    vector_rows = connection.execute(
        f"""SELECT {cols}, 1 - (c.embedding <=> %s::vector) AS similarity
            FROM chunks c JOIN documents d ON d.id = c.document_id
            WHERE {predicate}
            ORDER BY c.embedding <=> %s::vector LIMIT %s""",
        (vector, *args, vector, limit),
    ).fetchall()
    if not hybrid:
        return [vector_rows]
    lexical_rows = connection.execute(
        f"""SELECT {cols}, ts_rank_cd(c.search_text, plainto_tsquery('english', %s))
                   AS lexical_score
            FROM chunks c JOIN documents d ON d.id = c.document_id
            WHERE {predicate} AND c.search_text @@ plainto_tsquery('english', %s)
            ORDER BY lexical_score DESC LIMIT %s""",
        (query, *args, query, limit),
    ).fetchall()
    return [vector_rows, lexical_rows]


def reciprocal_rank_fusion(result_lists: list[list[dict]], k: int = 60) -> list[dict]:
    merged: dict[UUID, dict] = {}
    for rows in result_lists:
        for rank, row in enumerate(rows, 1):
            key = row["id"]
            if key not in merged:
                merged[key] = {**row, "score": 0.0, "max_similarity": -1.0,
                               "lexical_hit": False}
            item = merged[key]
            item["score"] += 1 / (k + rank)
            if "similarity" in row:
                item["max_similarity"] = max(item["max_similarity"],
                                             float(row.get("similarity", -1)))
            if "lexical_score" in row:
                item["lexical_hit"] = True
    return sorted(merged.values(), key=lambda item: item["score"], reverse=True)


def recency_boost(passages: list[dict]) -> list[dict]:
    """Small bounded boost relative to the newest dated retrieved document."""
    dated = [item["document_date"] for item in passages if item["document_date"]]
    if not dated:
        return passages
    newest: date = max(dated)
    boosted = []
    for item in passages:
        updated = item.copy()
        if item["document_date"]:
            age_years = max(0, (newest - item["document_date"]).days / 365.25)
            provenance = 0.5 if item["date_source"] in {"pdf_metadata", "docx_metadata"} else 1
            updated["score"] *= 1 + 0.02 * max(0, 1 - age_years / 5) * provenance
        boosted.append(updated)
    return sorted(boosted, key=lambda item: item["score"], reverse=True)


def diversify(passages: list[dict], cap: int = 2) -> list[dict]:
    counts: dict[UUID, int] = {}
    chosen = []
    for item in passages:
        document_id = item["document_id"]
        if counts.get(document_id, 0) < cap:
            chosen.append(item)
            counts[document_id] = counts.get(document_id, 0) + 1
    return chosen


def _search(connection, question: str, queries: list[str], vectors: list[list[float]],
            settings: Settings, stages: Stages, allowed_ids: list[UUID] | None,
            candidate_ids: list[UUID] | None, user_id: UUID | None) -> list[dict]:
    rows = []
    for query, vector in zip(queries, vectors, strict=True):
        rows.extend(search_chunks(connection, query,
                                  db.vector_literal(vector, settings.embedding_dimensions),
                                  settings.embedding_model, allowed_ids, candidate_ids,
                                  hybrid=stages.hybrid_search, user_id=user_id))
    return reciprocal_rank_fusion(rows)[:30]


def retrieve(question: str, settings: Settings, embedder: Embedder,
             expander: QueryExpander, reranker: Reranker | None,
             stages: Stages, allowed_ids: list[UUID] | None = None,
             user_id: UUID | None = None) -> list[dict]:
    queries = [question]
    if stages.query_expansion:
        for variant in expander.expand_queries(question):
            cleaned = variant.strip()
            if cleaned and cleaned.lower() not in {q.lower() for q in queries}:
                queries.append(cleaned)
            if len(queries) == 5:
                break
    vectors = embedder.embed(queries)
    if len(vectors) != len(queries):
        raise ValueError("Embedder returned the wrong number of query vectors")
    with db.connect(settings.database_url) as connection:
        candidates = None
        if stages.summary_search:
            summary_ids = []
            for vector in vectors:
                hits = search_summaries(connection,
                                        db.vector_literal(vector, settings.embedding_dimensions),
                                        settings.embedding_model, allowed_ids, user_id=user_id)
                summary_ids.extend(row["document_id"] for row in hits)
            candidates = list(dict.fromkeys(summary_ids))
        passages = _search(connection, question, queries, vectors, settings, stages,
                           allowed_ids, candidates, user_id)
        if stages.summary_search and not passages:
            passages = _search(connection, question, queries, vectors, settings, stages,
                               allowed_ids, None, user_id)
    if stages.recency_boost:
        passages = recency_boost(passages)
    if stages.diversity:
        passages = diversify(passages)
    if stages.reranking and passages:
        if reranker is None:
            raise ValueError("Reranker is required when reranking is enabled")
        scores = reranker.score(question, [item["content"] for item in passages])
        if len(scores) != len(passages):
            raise ValueError("Reranker returned the wrong number of scores")
        passages = sorted((replace_score(item, score) for item, score in
                           zip(passages, scores, strict=True)),
                          key=lambda item: item["rerank_score"], reverse=True)
    return passages[:6]


def replace_score(item: dict, score: float) -> dict:
    updated = item.copy()
    updated["rerank_score"] = score
    return updated


def with_overrides(stages: Stages, overrides: dict[str, bool | None]) -> Stages:
    return replace(stages, **{key: value for key, value in overrides.items()
                              if value is not None})
