# Intent threshold sweep

- Run (UTC): 2026-12-07T16:25:31+00:00
- Mode: `offline-retrieval` (no LLM, no network, no web fallback)
- Corpus: 8 synthetic healthcare policy documents
- Chunking: production 120 words, 12 overlap
- Gold set: 50 questions (40 RAG_QUERY, 10 DIRECT_LLM)
- Positive class for precision/recall: RAG_QUERY
- Plot: `docs/evaluation/threshold-sweep.svg`

`IntentClassifier` routes to RAG if the best lexical cosine is at least the cosine floor, or if content-word coverage is at least the coverage floor and the cosine is at least 0.05. The second rule is why lowering the cosine floor alone does not cover every case.

## Current setting: cosine 0.20, coverage 0.50

| RAG precision | RAG recall | F1 | Accuracy |
|---:|---:|---:|---:|
| 0.976 | 1.000 | 0.988 | 0.980 |

## Cosine sweep at coverage 0.50

| Cosine floor | RAG precision | RAG recall | F1 | Accuracy |
|---:|---:|---:|---:|---:|
| 0.00 | 0.870 | 1.000 | 0.930 | 0.880 |
| 0.05 | 0.976 | 1.000 | 0.988 | 0.980 |
| 0.10 | 0.976 | 1.000 | 0.988 | 0.980 |
| 0.15 | 0.976 | 1.000 | 0.988 | 0.980 |
| 0.20 | 0.976 | 1.000 | 0.988 | 0.980 |
| 0.25 | 0.976 | 1.000 | 0.988 | 0.980 |
| 0.30 | 0.976 | 1.000 | 0.988 | 0.980 |
| 0.35 | 0.976 | 1.000 | 0.988 | 0.980 |
| 0.40 | 0.976 | 1.000 | 0.988 | 0.980 |
| 0.45 | 0.976 | 1.000 | 0.988 | 0.980 |
| 0.50 | 0.976 | 1.000 | 0.988 | 0.980 |

## Best 10 grid points

| Cosine floor | Coverage floor | RAG precision | RAG recall | F1 | Accuracy |
|---:|---:|---:|---:|---:|---:|
| 0.10 | 0.70 | 1.000 | 1.000 | 1.000 | 1.000 |
| 0.10 | 0.80 | 1.000 | 1.000 | 1.000 | 1.000 |
| 0.10 | 0.90 | 1.000 | 1.000 | 1.000 | 1.000 |
| 0.05 | 0.30 | 0.976 | 1.000 | 0.988 | 0.980 |
| 0.10 | 0.30 | 0.976 | 1.000 | 0.988 | 0.980 |
| 0.15 | 0.30 | 0.976 | 1.000 | 0.988 | 0.980 |
| 0.20 | 0.30 | 0.976 | 1.000 | 0.988 | 0.980 |
| 0.25 | 0.30 | 0.976 | 1.000 | 0.988 | 0.980 |
| 0.30 | 0.30 | 0.976 | 1.000 | 0.988 | 0.980 |
| 0.35 | 0.30 | 0.976 | 1.000 | 0.988 | 0.980 |

Best RAG F1: **1.000** at cosine 0.10, coverage 0.70 (precision 1.000, recall 1.000, accuracy 1.000).

I kept the 0.20/0.50 defaults. The gold set is deliberately small and has only 10 DIRECT_LLM examples, so a grid search that maximizes F1 on these 50 questions would overfit the labels. The sweep is evidence for the default being in a reasonable region, not a reason to tune on the eval set. The one observed route error and its effect are documented in `docs/failure-analysis.md`.

## Reproduce

```bash
python scripts/eval_threshold.py
```
