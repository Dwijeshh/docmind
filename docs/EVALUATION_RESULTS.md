# M4 retrieval results

The [CI run for the corrected score scale](https://github.com/Dwijeshh/docmind/actions/runs/53004991686) indexed the `m4-synthetic-v1` corpus with `BAAI/bge-small-en-v1.5` and compared retrieval stages across 50 labeled questions (30 specific, 20 broad). The reranking stages used `cross-encoder/ms-marco-MiniLM-L6-v2`. All documents and questions are fictional. The report artifact is named `m4-retrieval-report`; its dataset SHA-256 is `cf976d27d9aa4189081452bdf4ea9d9910af4f5c192272e8a6ce03908cc65b83`.

| Configuration | Recall@1 | Recall@3 | Recall@6 | MRR@6 |
| --- | ---: | ---: | ---: | ---: |
| Vector baseline | 0.615 | 0.950 | 0.990 | 0.885 |
| + summary selection | 0.615 | 0.950 | 0.990 | 0.885 |
| + hybrid search | 0.615 | 0.950 | 0.990 | 0.885 |
| + diversity | 0.615 | 0.950 | 0.990 | 0.885 |
| + date adjustment | 0.615 | 0.950 | 0.990 | 0.885 |
| + reranking, without date adjustment | 0.565 | 0.890 | 0.970 | 0.835 |
| + reranking, with date adjustment | 0.565 | 0.890 | 0.970 | 0.835 |

At k=6, the vector baseline found every labeled passage for the 30 specific questions and 97.5% of the labeled passages for the 20 broad questions. With reranking, those values were 100% and 92.5%. The baseline's main miss was question B20, which requires four record-retention sections; only two reached its top six. The authored summaries, small corpus, and strongly worded questions likely make the baseline unusually strong. No claim about 200+ documents follows from these numbers.

The first run used an absolute `0.02` date addition and fell from 0.990 to 0.520 Recall@6 before reranking. Changing the addition to a maximum 2% multiplier of each fused score restored the baseline's rankings on this corpus. That correction prevents a date bonus from overwhelming the much smaller RRF scores. It does not prove the 2% value is optimal.

**Local demo tuning:** Disable the cross encoder by default because it reduced both Recall@6 and MRR@6 on this set and adds model cost. The `RERANKING_ENABLED` switch still enables it for other collections. Summary selection, hybrid search, diversity, and date adjustment remain configurable; their unchanged scores here are not evidence that they are useless at larger scale.

**Not measured:** Query expansion was off in this CI run, and no generated answers were scored. Answer correctness and faithfulness remain **TBD** until a full Ollama answer run receives complete evidence-backed human reviews under the [rubric](EVALUATION.md). Latency and cost comparisons, access-filter performance at 200+ documents, and held-out question quality remain future checks.
