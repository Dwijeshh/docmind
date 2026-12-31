import json
import os
from dataclasses import replace
from datetime import date
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from docmind import auth, db, retrieval
from docmind.answering import NOT_FOUND, answer_prompt, source_payload, validate_answer
from docmind.api import create_app
from docmind.config import Settings
from docmind.retrieval import (
    Stages,
    diversify,
    recency_boost,
    reciprocal_rank_fusion,
    retrieve,
    search_chunks,
    search_summaries,
)


class FakeEmbedder:
    model_name = "BAAI/bge-small-en-v1.5"
    dimensions = 384

    def embed(self, texts):
        axis = 1 if any("unrelated" in text.lower() for text in texts) else 0
        return [[float(index == axis) for index in range(384)] for _ in texts]


class FakeProvider:
    def __init__(self, answer="Annual leave is 20 days [S1]."):
        self.response = answer
        self.expansions = 0

    def expand_queries(self, question):
        self.expansions += 1
        return ["annual leave", "staff vacation"]

    def answer(self, prompt):
        self.prompt = prompt
        return self.response


class FakeReranker:
    def __init__(self):
        self.calls = 0

    def score(self, question, passages):
        self.calls += 1
        return [float(len(passage)) for passage in passages]


@pytest.fixture
def seeded(tmp_path, monkeypatch):
    url = os.getenv("TEST_DATABASE_URL")
    if not url:
        pytest.skip("TEST_DATABASE_URL is required for PostgreSQL integration tests")
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("UPLOAD_DIR", str(tmp_path))
    settings = Settings.from_env()
    db.initialize_schema(url)
    with db.connect(url) as connection:
        connection.execute("TRUNCATE documents CASCADE")
        connection.execute("TRUNCATE users CASCADE")
        records = []
        for name, content, when in [
            ("older.txt", "Annual leave is 20 days.", date(2024, 1, 1)),
            ("newer.txt", "Annual leave is 25 days.", date(2025, 1, 1)),
        ]:
            digest = uuid4().hex * 2
            document = connection.execute(
                """INSERT INTO documents
                   (filename, file_type, content_sha256, storage_path, document_date,
                    date_source, status) VALUES (%s, 'txt', %s, %s, %s, 'upload', 'ready')
                   RETURNING id""",
                (name, digest, str(tmp_path / name), when),
            ).fetchone()["id"]
            vector = db.vector_literal([1.0] + [0.0] * 383, 384)
            connection.execute(
                """INSERT INTO chunks
                   (document_id, ordinal, content, page_number, section, locator,
                    token_count, embedding_model, embedding)
                   VALUES (%s, 0, %s, NULL, 'Leave', 'text lines 1-1', 5, %s, %s::vector)""",
                (document, content, settings.embedding_model, vector),
            )
            connection.execute(
                """INSERT INTO document_summaries
                   (document_id, content, summary_provider, summary_model,
                    embedding_model, embedding)
                   VALUES (%s, %s, 'test', 'test', %s, %s::vector)""",
                (document, content, settings.embedding_model, vector),
            )
            records.append(document)
    yield settings, records
    with db.connect(url) as connection:
        connection.execute("TRUNCATE documents CASCADE")
        connection.execute("TRUNCATE users CASCADE")


@pytest.fixture
def admin_headers(seeded):
    settings, _ = seeded
    with db.connect(settings.database_url) as connection:
        auth.create_user(connection, "localadmin", "synthetic-password-123", ["admin"])
        token, _ = auth.login(connection, "localadmin", "synthetic-password-123")
    return {"Authorization": f"Bearer {token}"}


def test_rrf_merges_duplicates_and_diversity():
    first, second = uuid4(), uuid4()
    rows = reciprocal_rank_fusion([
        [{"id": first, "document_id": first, "similarity": 0.8},
         {"id": second, "document_id": second, "similarity": 0.7}],
        [{"id": second, "document_id": second, "lexical_score": 0.2},
         {"id": first, "document_id": first, "lexical_score": 0.1}],
    ])
    assert {row["id"] for row in rows} == {first, second}
    assert rows[0]["score"] == rows[1]["score"]
    assert all(row["lexical_hit"] for row in rows)
    assert len(diversify([rows[0], rows[0], rows[1]], cap=1)) == 2


def test_recency_boost_respects_unknown_and_metadata_dates():
    common = {"score": 0.5, "document_id": uuid4()}
    rows = [{**common, "document_date": None, "date_source": None},
            {**common, "document_date": date(2025, 1, 1), "date_source": "pdf_metadata"},
            {**common, "document_date": date(2025, 1, 1), "date_source": "upload"}]
    ranked = recency_boost(rows)
    assert [item["date_source"] for item in ranked] == ["upload", "pdf_metadata", None]
    assert rows[0]["score"] == 0.5


def test_recency_boost_cannot_overwhelm_stronger_retrieval_score():
    rows = [{"score": 0.01, "document_id": uuid4(),
             "document_date": date(2025, 1, 1), "date_source": "upload"},
            {"score": 0.018, "document_id": uuid4(),
             "document_date": date(2024, 1, 1), "date_source": "upload"}]
    ranked = recency_boost(rows)
    assert ranked[0]["score"] > ranked[1]["score"]
    assert ranked[0]["document_date"] == date(2024, 1, 1)


def test_local_default_skips_cross_encoder_after_evaluation(monkeypatch):
    monkeypatch.delenv("RERANKING_ENABLED", raising=False)
    assert not Settings.from_env().reranking_enabled
    monkeypatch.setenv("RERANKING_ENABLED", "true")
    assert Settings.from_env().reranking_enabled


def test_sql_filter_is_inside_summary_and_chunk_search(seeded):
    settings, records = seeded
    vector = db.vector_literal([1.0] + [0.0] * 383, 384)
    with db.connect(settings.database_url) as connection:
        summaries = search_summaries(connection, vector, settings.embedding_model, [records[0]])
        chunks = search_chunks(connection, "annual leave", vector, settings.embedding_model,
                               [records[0]], None, hybrid=True)
        denied = search_chunks(connection, "annual leave", vector, settings.embedding_model,
                               [], None, hybrid=True)
    assert {row["document_id"] for row in summaries} == {records[0]}
    assert {row["document_id"] for group in chunks for row in group} == {records[0]}
    assert all(not group for group in denied)


def test_all_stages_on_and_off(seeded):
    settings, _ = seeded
    provider, reranker = FakeProvider(), FakeReranker()
    enabled = retrieve("annual leave", settings, FakeEmbedder(), provider, reranker,
                       Stages())
    disabled = retrieve("annual leave", settings, FakeEmbedder(), provider, reranker,
                        Stages(False, False, False, False, False, False))
    assert provider.expansions == 1
    assert reranker.calls == 1
    assert len(enabled) == len(disabled) == 2
    assert "rerank_score" in enabled[0] and "rerank_score" not in disabled[0]
    assert all(item["document_date"] for item in enabled)


@pytest.mark.parametrize("stage", ["query_expansion", "summary_search", "hybrid_search",
                                   "diversity", "recency_boost", "reranking"])
def test_each_stage_switch(seeded, monkeypatch, stage):
    settings, _ = seeded
    calls = []
    for name in ("search_summaries", "search_chunks", "diversify", "recency_boost"):
        original = getattr(retrieval, name)

        def wrapped(*args, _name=name, _original=original, **kwargs):
            calls.append((_name, kwargs))
            return _original(*args, **kwargs)

        monkeypatch.setattr(retrieval, name, wrapped)
    provider, reranker = FakeProvider(), FakeReranker()
    off = Stages(False, False, False, False, False, False)
    retrieve("annual leave", settings, FakeEmbedder(), provider, reranker, off)
    baseline = len(calls)
    assert provider.expansions == reranker.calls == 0
    retrieve("annual leave", settings, FakeEmbedder(), provider, reranker,
             replace(off, **{stage: True}))
    added = calls[baseline:]
    if stage == "query_expansion":
        assert provider.expansions == 1
    if stage == "reranking":
        assert reranker.calls == 1
    if stage == "summary_search":
        assert any(name == "search_summaries" for name, _ in added)
    if stage == "hybrid_search":
        assert any(name == "search_chunks" and options["hybrid"] for name, options in added)
    if stage in {"diversity", "recency_boost"}:
        assert any(name == ("diversify" if stage == "diversity" else "recency_boost")
                   for name, _ in added)


def test_citation_validation_and_conflict_prompt(seeded):
    settings, _ = seeded
    passages = retrieve("annual leave", settings, FakeEmbedder(), FakeProvider(),
                        FakeReranker(), Stages())
    sources = source_payload(passages)
    prompt = answer_prompt("annual leave", sources)
    assert "2024-01-01" in prompt and "2025-01-01" in prompt
    assert "20 days" in prompt and "25 days" in prompt
    assert validate_answer("Old policy says 20 days [S1]. New says 25 days [S2].",
                           sources) != NOT_FOUND
    assert validate_answer("Unsupported claim [S99].", sources) == NOT_FOUND
    assert validate_answer("Uncited claim.", sources) == NOT_FOUND


def _events(response):
    return [json.loads(line[6:]) for line in response.text.splitlines()
            if line.startswith("data: ")]


def test_ask_stream_citations_and_not_found(seeded, admin_headers):
    settings, records = seeded
    provider = FakeProvider("The sources report different annual leave amounts [S1][S2].")
    app = create_app(settings, embedder=FakeEmbedder(), answer_provider=provider,
                     reranker=FakeReranker(), allowed_documents=lambda: records)
    with TestClient(app) as client:
        response = client.post("/ask", json={"question": "annual leave"},
                               headers=admin_headers)
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/event-stream")
        events = _events(response)
        sources = next(event["sources"] for event in events if event["type"] == "sources")
        assert len(sources) == 2
        assert {source["document_date"] for source in sources} == {"2024-01-01", "2025-01-01"}
        assert all(source["highlighted_text"] for source in sources)
        assert any(event["type"] == "answer" for event in events)
        assert events[-1]["type"] == "done"

        absent = _events(client.post("/ask", json={"question": "unrelated question",
                                                  "stages": {"query_expansion": False}},
                                     headers=admin_headers))
        assert absent[0] == {"type": "answer", "text": NOT_FOUND}
        assert all(event["type"] != "sources" for event in absent)

        private = create_app(settings, embedder=FakeEmbedder(), answer_provider=provider,
                             reranker=FakeReranker(), allowed_documents=lambda: [])
        with TestClient(private) as other:
            denied = _events(other.post("/ask", json={"question": "annual leave"},
                                        headers=admin_headers))
            assert denied[0] == {"type": "answer", "text": NOT_FOUND}
