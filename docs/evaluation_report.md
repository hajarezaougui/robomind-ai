# RoboMind AI — Evaluation Report

_Generated 2026-12-11T21:42:00+00:00 by `python -m app.evaluation.run_eval`._

## Configuration

- Embedder: `hashing-v1-2048`
- Reranker: `lexical-idf`
- LLM: `offline (extractive fallback)`
- Chunking: 900 chars / 150 overlap; abstention threshold 0.3
- Eval set: 18 answerable questions (10 EN, 8 FR) + 4 unanswerable; 4 sample documents (TXT, DOCX, 2 PDF)

## Retrieval (answerable questions)

| Mode | P@1 | P@3 | P@5 | R@1 | R@3 | R@5 | MRR |
|---|---|---|---|---|---|---|---|
| semantic | 0.778 | 0.407 | 0.256 | 0.75 | 1.0 | 1.0 | 0.889 |
| bm25 | 0.889 | 0.389 | 0.256 | 0.861 | 1.0 | 1.0 | 0.944 |
| hybrid | 0.778 | 0.407 | 0.256 | 0.75 | 1.0 | 1.0 | 0.889 |
| hybrid_rerank | 0.944 | 0.407 | 0.256 | 0.889 | 1.0 | 1.0 | 0.972 |

Precision@K has a ceiling below 1.0 on this set because most questions have exactly one relevant chunk (P@5 ≤ 0.2 when one relevant chunk exists), so compare modes by Recall@K and MRR as well.

## End-to-end answer quality

| Metric | Value |
|---|---|
| Faithfulness (claims supported by cited sources, rule-based) | 1.0 |
| Answer relevance (expected-keyword recall) | 0.889 |
| False abstention rate (answerable but refused) | 0.0 |
| False warnings (ℹ/⚠) on answerable questions | 0.0 |
| Unanswerable handled (abstained or flagged) | 1.0 |
| Latency mean / p50 / p95 (ms) | 16 / 16 / 23 |

## Per-question results

| ID | Path | Faithful. | Keyword recall | Conf. | Abstained | Flagged | ms |
|---|---|---|---|---|---|---|---|
| en-01 | supervisor > rag > technical > verification | 1.0 | 1.0 | 0.96 | False | False | 18 |
| en-02 | supervisor > rag > technical > verification | 1.0 | 1.0 | 0.908 | False | False | 12 |
| en-03 | supervisor > rag > technical > verification | 1.0 | 1.0 | 0.829 | False | False | 13 |
| en-04 | supervisor > rag > analysis > technical > verification | 1.0 | 1.0 | 0.831 | False | False | 19 |
| en-05 | supervisor > rag > analysis > technical > verification | 1.0 | 1.0 | 0.8 | False | False | 16 |
| en-06 | supervisor > rag > technical > verification | 1.0 | 0.5 | 0.801 | False | False | 16 |
| en-07 | supervisor > rag > technical > verification | 1.0 | 1.0 | 0.879 | False | False | 16 |
| en-08 | supervisor > rag > analysis > technical > verification | 1.0 | 0.0 | 0.773 | False | False | 16 |
| en-09 | supervisor > rag > technical > verification | 1.0 | 1.0 | 0.846 | False | False | 15 |
| en-10 | supervisor > rag > technical > verification | 1.0 | 1.0 | 0.874 | False | False | 14 |
| fr-01 | supervisor > rag > technical > verification | 1.0 | 1.0 | 0.975 | False | False | 16 |
| fr-02 | supervisor > rag > technical > verification | 1.0 | 0.5 | 0.787 | False | False | 15 |
| fr-03 | supervisor > rag > technical > verification | 1.0 | 1.0 | 0.805 | False | False | 15 |
| fr-04 | supervisor > rag > analysis > technical > verification | 1.0 | 1.0 | 0.824 | False | False | 17 |
| fr-05 | supervisor > rag > analysis > technical > verification | 1.0 | 1.0 | 1.0 | False | False | 17 |
| un-01 | supervisor > rag > insufficient | None | None | 0.0 | True | False | 8 |
| un-02 | supervisor > rag > technical > verification | 1.0 | None | 0.474 | False | True | 16 |
| un-03 | supervisor > rag > technical > verification | 0.5 | None | 0.292 | False | True | 15 |
| un-04 | supervisor > rag > technical > verification | 0.5 | None | 0.277 | False | True | 15 |
| fr-jet-01 | supervisor > rag > technical > verification | 1.0 | 1.0 | 1.0 | False | False | 23 |
| fr-jet-02 | supervisor > rag > technical > verification | 1.0 | 1.0 | 0.9 | False | False | 23 |
| fr-jet-03 | supervisor > rag > technical > verification | 1.0 | 1.0 | 0.822 | False | False | 23 |
