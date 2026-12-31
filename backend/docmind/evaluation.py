"""Reproducible synthetic retrieval evaluation and human answer review."""

import argparse
import hashlib
import json
from dataclasses import asdict
from datetime import date, datetime, timezone
from pathlib import Path
from statistics import mean
from typing import Any

from docmind import db
from docmind.answering import NOT_FOUND, answer_prompt, source_payload, sufficient, validate_answer
from docmind.chunking import ChunkDraft
from docmind.config import Settings
from docmind.embeddings import Embedder, SentenceTransformerEmbedder
from docmind.llm import OllamaSummaryProvider
from docmind.retrieval import CrossEncoderReranker, Stages, retrieve


class NoExpansion:
    def expand_queries(self, question: str) -> list[str]:
        return []


def load_dataset(path: Path) -> dict:
    data = json.loads(path.read_text(encoding="utf-8"))
    documents = data.get("documents", [])
    questions = data.get("questions", [])
    if not data.get("version") or len(documents) < 2 or len(questions) < 50:
        raise ValueError("Evaluation set needs a version, documents, and at least 50 questions")
    keys = [item["key"] for item in documents]
    filenames = [item["filename"] for item in documents]
    ids = [item["id"] for item in questions]
    if len(set(keys)) != len(keys) or len(set(filenames)) != len(filenames):
        raise ValueError("Document keys and filenames must be unique")
    if len(set(ids)) != len(ids):
        raise ValueError("Question IDs must be unique")
    sections = {}
    for item in documents:
        date.fromisoformat(item["date"])
        if not item["summary"].strip() or not item["sections"]:
            raise ValueError(f"Document {item['key']} needs a summary and sections")
        names = [section["heading"] for section in item["sections"]]
        if len(set(names)) != len(names) or not all(
            section["text"].strip() for section in item["sections"]
        ):
            raise ValueError(f"Document {item['key']} has duplicate or empty sections")
        sections[item["key"]] = set(names)
    types = {item["type"] for item in questions}
    if types != {"SPECIFIC", "BROAD"}:
        raise ValueError("Evaluation set needs both SPECIFIC and BROAD questions")
    for item in questions:
        if not item["question"].strip() or not item["expected"]:
            raise ValueError(f"Question {item['id']} needs text and expected sources")
        labels = [(ref["document"], ref["section"]) for ref in item["expected"]]
        if len(set(labels)) != len(labels):
            raise ValueError(f"Question {item['id']} repeats an expected source")
        if any(doc not in sections or section not in sections[doc] for doc, section in labels):
            raise ValueError(f"Question {item['id']} references an unknown source")
        if item["type"] == "BROAD" and len({doc for doc, _ in labels}) < 2:
            raise ValueError(f"Broad question {item['id']} needs multiple documents")
    return data


def document_text(item: dict) -> str:
    return "\n\n".join(
        [f"# {item['filename']}", f"Effective date: {item['date']}. Fictional test policy."]
        + [f"## {section['heading']}\n{section['text']}" for section in item["sections"]]
    ) + "\n"


def prepare(data: dict, settings: Settings, embedder: Embedder) -> dict[str, str]:
    """Index the labeled corpus in an isolated evaluation database."""
    db.initialize_schema(settings.database_url)
    result = {}
    for item in data["documents"]:
        content = document_text(item).encode()
        day = date.fromisoformat(item["date"])
        chunks = [ChunkDraft(
            content=f"{section['heading']}. {section['text']}",
            token_count=len(section["text"].split()), page_number=None,
            section=section["heading"], locator=f"section: {section['heading']}",
        ) for section in item["sections"]]
        vectors = embedder.embed([chunk.content for chunk in chunks] + [item["summary"]])
        if len(vectors) != len(chunks) + 1:
            raise ValueError("Embedder returned an unexpected vector count")
        with db.connect(settings.database_url) as connection:
            record = db.save_upload(connection, settings, item["filename"], "txt", content, day)
            db.save_index(
                connection, record["id"], document_date=day, date_source="upload",
                chunks=chunks, chunk_vectors=vectors[:-1], summary=item["summary"],
                summary_vector=vectors[-1], embedding_model=embedder.model_name,
                dimensions=embedder.dimensions, provider_name="synthetic-evaluation",
                summary_model=data["version"],
            )
            result[item["key"]] = str(record["id"])
    return result


def corpus_ids(data: dict, settings: Settings) -> dict[str, Any]:
    result = {}
    with db.connect(settings.database_url) as connection:
        for item in data["documents"]:
            digest = hashlib.sha256(document_text(item).encode()).hexdigest()
            row = connection.execute(
                "SELECT id, status FROM documents WHERE content_sha256 = %s", (digest,)
            ).fetchone()
            if row is None or row["status"] != "ready":
                raise ValueError(f"Run prepare first; {item['key']} is not ready")
            result[item["key"]] = row["id"]
    return result


def configurations(include_expansion: bool) -> dict[str, Stages]:
    configs = {
        "vector": Stages(False, False, False, False, False, False),
        "summary": Stages(False, True, False, False, False, False),
        "hybrid": Stages(False, True, True, False, False, False),
        "diversity": Stages(False, True, True, True, False, False),
        "recency": Stages(False, True, True, True, True, False),
        "reranking_no_recency": Stages(False, True, True, True, False, True),
        "reranking": Stages(False, True, True, True, True, True),
    }
    if include_expansion:
        configs["full"] = Stages(True, True, True, True, True, True)
    return configs


def case_metrics(expected: list[tuple[str, str]],
                 ranked: list[tuple[str, str]], k: int) -> dict[str, float]:
    relevant = set(expected)
    found = set(ranked[:k]) & relevant
    first = next((rank for rank, source in enumerate(ranked[:k], 1)
                  if source in relevant), None)
    return {"recall": len(found) / len(relevant),
            "reciprocal_rank": 1 / first if first else 0.0}


def summarize_cases(cases: list[dict], k: int) -> dict:
    groups = {"ALL": cases}
    groups.update({kind: [item for item in cases if item["type"] == kind]
                   for kind in ("SPECIFIC", "BROAD")})
    return {kind: {
        "count": len(items),
        "recall_at_k": round(mean(item["metrics"][str(k)]["recall"] for item in items), 4),
        "mrr": round(mean(item["metrics"][str(k)]["reciprocal_rank"] for item in items), 4),
    } for kind, items in groups.items() if items}


def evaluate(data: dict, settings: Settings, embedder: Embedder, *,
             include_expansion: bool = False, answers: bool = False,
             expander=None, reranker=None) -> dict:
    ids = corpus_ids(data, settings)
    allowed = list(ids.values())
    key_by_id = {value: key for key, value in ids.items()}
    configs = configurations(include_expansion)
    if answers and not include_expansion:
        raise ValueError("Answer generation requires the full configuration")
    if (include_expansion or answers) and settings.llm_provider != "ollama":
        raise ValueError("This evaluation only allows the local Ollama provider")
    provider = expander or (OllamaSummaryProvider(settings.ollama_base_url,
                                                 settings.ollama_model)
                            if include_expansion else NoExpansion())
    if any(stage.reranking for stage in configs.values()):
        reranker = reranker or CrossEncoderReranker(settings.reranker_model)
    results = {}
    for name, stages in configs.items():
        cases = []
        for question in data["questions"]:
            passages = retrieve(question["question"], settings, embedder, provider,
                                reranker if stages.reranking else None, stages, allowed)
            ranked = [(key_by_id[item["document_id"]], item["section"])
                      for item in passages]
            expected = [(ref["document"], ref["section"])
                        for ref in question["expected"]]
            case = {
                "id": question["id"], "type": question["type"],
                "question": question["question"], "expected": question["expected"],
                "ranked": [{"document": doc, "section": section}
                           for doc, section in ranked],
                "metrics": {str(k): case_metrics(expected, ranked, k) for k in (1, 3, 6)},
            }
            if answers and name == "full":
                if sufficient(passages, settings.minimum_evidence_similarity):
                    sources = source_payload(passages)
                    raw = provider.answer(answer_prompt(question["question"], sources))
                    answer = validate_answer(raw, sources)
                else:
                    sources, answer = [], NOT_FOUND
                case["answer"] = answer
                case["sources"] = sources
            cases.append(case)
        results[name] = {"stages": asdict(stages), "metrics": {
            str(k): summarize_cases(cases, k) for k in (1, 3, 6)
        }, "cases": cases}
    return {"dataset_version": data["version"],
            "dataset_sha256": hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest(),
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "embedding_model": embedder.model_name,
            "reranker_model": settings.reranker_model,
            "llm_model": settings.ollama_model if include_expansion else None,
            "document_count": len(ids), "question_count": len(data["questions"]),
            "configurations": results}


def score_reviews(report: dict, reviews: dict) -> dict:
    cases = report["configurations"]["full"]["cases"]
    if any("answer" not in item for item in cases):
        raise ValueError("Run evaluation with --answers before scoring reviews")
    by_id = {item["id"]: item for item in cases}
    if set(reviews) != set(by_id):
        raise ValueError("Reviews must contain exactly one judgment per question")
    for key, judgment in reviews.items():
        if judgment.get("correctness") not in (0, 1, 2) or \
                judgment.get("faithfulness") not in (0, 1, 2) or \
                not judgment.get("evidence", "").strip():
            raise ValueError(f"Review {key} needs 0–2 scores and an evidence note")
    return {kind: {"count": len(items),
                   "correctness": round(mean(reviews[item["id"]]["correctness"] / 2
                                             for item in items), 4),
                   "faithfulness": round(mean(reviews[item["id"]]["faithfulness"] / 2
                                            for item in items), 4)}
            for kind, items in {"ALL": cases, "SPECIFIC": [c for c in cases
                                                          if c["type"] == "SPECIFIC"],
                                "BROAD": [c for c in cases if c["type"] == "BROAD"]}.items()
            if items}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["prepare", "run", "score"])
    parser.add_argument("--dataset", type=Path, default=Path("samples/evaluation.json"))
    parser.add_argument("--output", type=Path, default=Path("data/m4-report.json"))
    parser.add_argument("--report", type=Path)
    parser.add_argument("--reviews", type=Path)
    parser.add_argument("--include-expansion", action="store_true")
    parser.add_argument("--answers", action="store_true")
    args = parser.parse_args()
    if args.command == "score":
        if args.report is None or args.reviews is None:
            parser.error("score requires --report and --reviews")
        report = json.loads(args.report.read_text(encoding="utf-8"))
        reviews = json.loads(args.reviews.read_text(encoding="utf-8"))
        result = score_reviews(report, reviews)
    else:
        data = load_dataset(args.dataset)
        settings = Settings.from_env()
        embedder = SentenceTransformerEmbedder(settings.embedding_model,
                                               settings.embedding_dimensions)
        if args.command == "prepare":
            result = {"document_ids": prepare(data, settings, embedder)}
        else:
            result = evaluate(data, settings, embedder,
                              include_expansion=args.include_expansion, answers=args.answers)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, default=str) + "\n", encoding="utf-8")
    print(f"Wrote {args.output}")


if __name__ == "__main__":
    main()
