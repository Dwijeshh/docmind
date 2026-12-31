"""Synthetic evaluation labels, metrics, review scores, and corpus indexing."""

import os
from pathlib import Path

import pytest

from docmind import db
from docmind.config import Settings
from docmind.evaluation import (case_metrics, corpus_ids, load_dataset, prepare,
                                score_reviews, summarize_cases)

DATASET = Path(__file__).resolve().parents[2] / "samples" / "evaluation.json"


class FakeEmbedder:
    model_name = "BAAI/bge-small-en-v1.5"
    dimensions = 384

    def embed(self, texts):
        return [[1.0] + [0.0] * 383 for _ in texts]


def test_labeled_corpus_has_fifty_reviewable_questions():
    data = load_dataset(DATASET)
    assert len(data["documents"]) == 10
    assert len(data["questions"]) == 50
    assert [sum(item["type"] == kind for item in data["questions"])
            for kind in ("SPECIFIC", "BROAD")] == [30, 20]
    assert all(reference["section"] for item in data["questions"]
               for reference in item["expected"])


def test_metrics_require_all_broad_sources_and_respect_k():
    expected = [("old", "Allowance"), ("new", "Allowance")]
    ranked = [("other", "Section"), ("new", "Allowance"),
              ("new", "Allowance"), ("old", "Allowance")]
    assert case_metrics(expected, ranked, 1) == {"recall": 0, "reciprocal_rank": 0}
    assert case_metrics(expected, ranked, 3) == {"recall": 0.5,
                                                  "reciprocal_rank": 0.5}
    assert case_metrics(expected, ranked, 6) == {"recall": 1,
                                                  "reciprocal_rank": 0.5}
    cases = [{"type": "SPECIFIC", "metrics": {"3": {"recall": 1,
              "reciprocal_rank": 1}}}, {"type": "BROAD", "metrics": {"3": {
              "recall": 0.5, "reciprocal_rank": 0.5}}}]
    assert summarize_cases(cases, 3)["ALL"] == {"count": 2, "recall_at_k": 0.75,
                                                  "mrr": 0.75}


def test_answer_scores_require_complete_evidence_backed_reviews():
    report = {"configurations": {"full": {"cases": [
        {"id": "S01", "type": "SPECIFIC", "answer": "20 days [S1]."},
        {"id": "B01", "type": "BROAD", "answer": "20 then 25 [S1][S2]."},
    ]}}}
    with pytest.raises(ValueError, match="exactly one"):
        score_reviews(report, {"S01": {"correctness": 2, "faithfulness": 2,
                                      "evidence": "Source S1"}})
    judgments = {"S01": {"correctness": 2, "faithfulness": 2,
                         "evidence": "S1 states 20 days"},
                 "B01": {"correctness": 1, "faithfulness": 2,
                         "evidence": "Both dates cited; one detail omitted"}}
    assert score_reviews(report, judgments)["ALL"] == {
        "count": 2, "correctness": 0.75, "faithfulness": 1.0}


def test_prepare_creates_isolated_labeled_chunks(tmp_path, monkeypatch):
    url = os.getenv("TEST_DATABASE_URL")
    if not url:
        pytest.skip("TEST_DATABASE_URL is required for PostgreSQL integration tests")
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("UPLOAD_DIR", str(tmp_path))
    settings = Settings.from_env()
    data = load_dataset(DATASET)
    db.initialize_schema(url)
    with db.connect(url) as connection:
        connection.execute("TRUNCATE documents CASCADE")
    try:
        created = prepare(data, settings, FakeEmbedder())
        assert len(created) == 10
        assert set(corpus_ids(data, settings)) == set(created)
        with db.connect(url) as connection:
            rows = connection.execute(
                "SELECT section, locator FROM chunks WHERE document_id = %s ORDER BY ordinal",
                (created["leave24"],),
            ).fetchall()
        assert [(row["section"], row["locator"]) for row in rows] == [
            ("Annual allowance", "section: Annual allowance"),
            ("Request notice", "section: Request notice"),
            ("Sick leave", "section: Sick leave"),
        ]
    finally:
        with db.connect(url) as connection:
            connection.execute("TRUNCATE documents CASCADE")
