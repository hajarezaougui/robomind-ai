# RoboMind AI — Evaluation Report

_Generated 2026-12-11T11:26:43+00:00 by `python -m app.evaluation.run_eval`._

## Configuration

- Embedder: `hashing-v1-2048`
- Reranker: `lexical-idf`
- LLM: `offline (extractive fallback)`
- Chunking: 300 chars / 50 overlap; abstention threshold 0.3
- Eval set: 15 answerable questions (10 EN, 5 FR) + 4 unanswerable; 3 sample documents (TXT, DOCX, PDF)

## Retrieval (answerable questions)

| Mode | P@1 | P@3 | P@5 | R@1 | R@3 | R@5 | MRR |
|---|---|---|---|---|---|---|---|
| semantic | 0.667 | 0.356 | 0.213 | 0.667 | 1.0 | 1.0 | 0.811 |
| bm25 | 0.733 | 0.356 | 0.213 | 0.733 | 1.0 | 1.0 | 0.856 |
| hybrid | 0.667 | 0.356 | 0.213 | 0.667 | 1.0 | 1.0 | 0.811 |
| hybrid_rerank | 0.867 | 0.333 | 0.213 | 0.867 | 0.933 | 1.0 | 0.917 |

Precision@K has a ceiling below 1.0 on this set because most questions have exactly one relevant chunk (P@5 ≤ 0.2 when one relevant chunk exists), so compare modes by Recall@K and MRR as well.

## End-to-end answer quality

| Metric | Value |
|---|---|
| Faithfulness (claims supported by cited sources, rule-based) | 1.0 |
| Answer relevance (expected-keyword recall) | 0.9 |
| False abstention rate (answerable but refused) | 0.067 |
| False warnings (ℹ/⚠) on answerable questions | 0.0 |
| Unanswerable handled (abstained or flagged) | 1.0 |
| Latency mean / p50 / p95 (ms) | 11 / 11 / 16 |

## Per-question results

| ID | Path | Faithful. | Keyword recall | Conf. | Abstained | Flagged | ms |
|---|---|---|---|---|---|---|---|
| en-01 | supervisor > rag > technical > verification | 1.0 | 1.0 | 0.96 | False | False | 16 |
| en-02 | supervisor > rag > technical > verification | 1.0 | 1.0 | 0.909 | False | False | 10 |
| en-03 | supervisor > rag > technical > verification | 1.0 | 1.0 | 0.836 | False | False | 12 |
| en-04 | supervisor > rag > analysis > technical > verification | 1.0 | 1.0 | 0.823 | False | False | 16 |
| en-05 | supervisor > rag > analysis > technical > verification | 1.0 | 1.0 | 0.787 | False | False | 16 |
| en-06 | supervisor > rag > technical > verification | 1.0 | 0.5 | 0.801 | False | False | 12 |
| en-07 | supervisor > rag > technical > verification | 1.0 | 1.0 | 0.806 | False | False | 10 |
| en-08 | supervisor > rag > insufficient | None | 0.0 | 0.0 | True | False | 6 |
| en-09 | supervisor > rag > technical > verification | 1.0 | 1.0 | 0.86 | False | False | 13 |
| en-10 | supervisor > rag > technical > verification | 1.0 | 1.0 | 0.879 | False | False | 10 |
| fr-01 | supervisor > rag > technical > verification | 1.0 | 1.0 | 0.84 | False | False | 12 |
| fr-02 | supervisor > rag > technical > verification | 1.0 | 1.0 | 0.806 | False | False | 12 |
| fr-03 | supervisor > rag > technical > verification | 1.0 | 1.0 | 0.808 | False | False | 10 |
| fr-04 | supervisor > rag > analysis > technical > verification | 1.0 | 1.0 | 0.826 | False | False | 13 |
| fr-05 | supervisor > rag > analysis > technical > verification | 1.0 | 1.0 | 1.0 | False | False | 11 |
| un-01 | supervisor > rag > insufficient | None | None | 0.0 | True | False | 6 |
| un-02 | supervisor > rag > technical > verification | 1.0 | None | 0.481 | False | True | 11 |
| un-03 | supervisor > rag > technical > verification | 0.5 | None | 0.295 | False | True | 11 |
| un-04 | supervisor > rag > technical > verification | 0.5 | None | 0.271 | False | True | 11 |
