# M4 evaluation protocol

## Corpus and labels

`samples/evaluation.json` is versioned fictional material: ten dated policy documents, three labeled sections each, and 50 questions (30 `SPECIFIC`, 20 `BROAD`). Each expected source names a document key and a section locator. Broad questions require evidence from at least two documents. The corpus is deliberately small and tests retrieval mechanics and dated conflicts; it does not establish performance for the 200+ document target. Edit labels only with a new dataset version and retain the prior version for comparison.

The preparation command indexes authored section text and authored summaries with the configured embedding model. It bypasses the ingestion worker and LLM summarizer so retrieval comparisons use a fixed corpus. It writes only to the configured database and upload directory; use a dedicated disposable evaluation database. The measured query set is restricted to those ten document IDs even if the database contains other material.

## Run locally

From the repository root, with a dedicated database and `DATABASE_URL` / `UPLOAD_DIR` configured:

```text
cd backend
pip install -e '.[ml,test]'
cd ..
python -m docmind.evaluation prepare --dataset samples/evaluation.json
python -m docmind.evaluation run --dataset samples/evaluation.json --output data/m4-report.json
```

The default run needs the local BGE embedding model and cross encoder. It compares vector search with cumulative summary selection, hybrid search, diversity, date boost, and reranking. Every configuration records its stage switches, ranked document/section pairs, per-question metrics, and aggregate results by question type. `--include-expansion` adds the full configuration with local Ollama query expansion; it requires an Ollama model at `OLLAMA_BASE_URL`. `--include-expansion --answers` also generates answers for human review. The harness rejects a non-Ollama provider for these optional steps to avoid accidental paid API use.

The report includes the dataset version and SHA-256 digest, model names, UTC generation time, document and question counts, and metrics at `k=1,3,6`. Keep the report together with the code commit and model revisions used to produce it. Do not compare runs whose corpus, labels, or embedding model changed without identifying those changes.

## Retrieval scoring

For a question, a relevant result is a unique `(document, section)` pair listed in `expected`. **Recall@k** is the number of distinct expected pairs in the top `k` divided by the number of expected pairs. **MRR@k** is the reciprocal of the first rank at or before `k` that contains an expected pair, or zero if none does. For broad questions, MRR rewards locating one source while Recall requires all labeled sources. Aggregate scores are arithmetic means across questions, reported for `SPECIFIC`, `BROAD`, and all questions. A repeated passage cannot count twice toward Recall.

These labels do not cover every plausible supporting passage, so inspect low-scoring cases before changing ranking defaults. The 50 questions also share topics and wording with the authored corpus; they are diagnostic, not an unbiased external benchmark.

## Answer review

Run with `--include-expansion --answers` to generate a report containing each answer and exact source passages. A reviewer creates a JSON object keyed by **every** question ID, for example:

```json
{
  "S01": {"correctness": 2, "faithfulness": 2, "evidence": "The answer states 20 days and cites the 2024 allowance passage."}
}
```

Complete all 50 entries before scoring. Then run:

```text
python -m docmind.evaluation score --report data/m4-report.json --reviews data/reviews.json --output data/m4-answer-scores.json
```

Use this rubric for both scores:

| Score | Correctness | Faithfulness |
| --- | --- | --- |
| 0 | Wrong, unsupported, or says not found when the labeled corpus answers it | Factual claims conflict with or lack support in the cited passages |
| 1 | Partly correct; omits a required year, figure, or side of a conflict | Some factual claims are supported, but at least one is weakly supported or uncited |
| 2 | Correct and complete for the question, including both dated sides where requested | Every factual claim is supported by the cited source text and dates are represented accurately |

The evidence note should quote or point to the decisive passage and explain any deduction. Reviewers should read the answer and cited passages without seeing the retrieval configuration name. The score command requires a complete set of judgments and reports the mean score divided by two for each question type. These human judgments are separate from automated citation-ID validation. If no completed reviews exist, answer correctness and faithfulness remain **TBD**.

## Tuning rule

Choose a retrieval change only when it improves the relevant question group without a material regression in the other group. Compare per-case rankings, latency, and model cost before changing a default. Because the corpus is small, treat gains as hypotheses for a larger held-out set. Do not tune on the same 50 labels and call the result a generalization estimate. Record any chosen defaults and their tradeoffs in `docs/DECISIONS.md`.
