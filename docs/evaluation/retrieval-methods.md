# Retrieval-method comparison

- Run (UTC): 2026-12-07T16:27:38+00:00
- Mode: `offline-retrieval` (no LLM, no network, no web fallback)
- Corpus: 8 synthetic healthcare policy documents
- Gold set: 50 questions (40 RAG, 10 direct)
- Chunking held fixed: 120 words, 12 words overlap
- Dense model: `sentence-transformers/all-MiniLM-L6-v2` via fastembed (ONNX)
- Reranker: `Xenova/ms-marco-MiniLM-L-6-v2` cross-encoder via fastembed

| Method | Recall@1 | Recall@3 | Recall@5 | MRR | nDCG@5 | Passage@5 | Detail |
|---|---:|---:|---:|---:|---:|---:|---|
| tfidf | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | production TF-IDF + content-word coverage boost |
| bm25 | 0.975 | 1.000 | 1.000 | 0.988 | 0.991 | 1.000 | Okapi BM25 (k1=1.5, b=0.75) |
| dense | 0.925 | 1.000 | 1.000 | 0.963 | 0.972 | 1.000 | fastembed ONNX sentence-transformers/all-MiniLM-L6-v2 (384d cosine) |
| hybrid | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | reciprocal rank fusion of TF-IDF, BM25, and dense MiniLM |
| hybrid_rerank | 0.950 | 1.000 | 1.000 | 0.975 | 0.982 | 1.000 | hybrid RRF top-20 candidates re-ranked by Xenova/ms-marco-MiniLM-L-6-v2 |

Best by nDCG@5/MRR/Recall@1: **tfidf** (nDCG@5 1.000, MRR 1.000, Recall@1 1.000).

Production TF-IDF remains the default: Recall@1 1.000, MRR 1.000, nDCG@5 1.000. The dense and reranker numbers are an experiment, not a runtime change; adding fastembed/ONNX models to the deployed service would change its size and cold-start behavior, so I did not adopt them for a gain that is not visible on this gold set.

## Non-perfect questions by method

### bm25

| Question | Gold | Rank | Passage@5 | Top sources |
|---|---|---:|---:|---|
| What is the copay for behavioral health telehealth visits? | telehealth-policy.md | 2 | yes | behavioral-health.md, telehealth-policy.md, telehealth-policy.md |

### dense

| Question | Gold | Rank | Passage@5 | Top sources |
|---|---|---:|---:|---|
| What is required before germline genetic testing? | oncology-prior-auth.md | 2 | yes | maternal-care.md, oncology-prior-auth.md, maternal-care.md |
| How quickly must an urgent behavioral health appointment be offered? | behavioral-health.md | 2 | yes | telehealth-policy.md, behavioral-health.md, behavioral-health.md |
| Is the crisis line available 24 hours a day? | behavioral-health.md | 2 | yes | telehealth-policy.md, behavioral-health.md, behavioral-health.md |

### hybrid_rerank

| Question | Gold | Rank | Passage@5 | Top sources |
|---|---|---:|---:|---|
| How quickly must an urgent behavioral health appointment be offered? | behavioral-health.md | 2 | yes | telehealth-policy.md, behavioral-health.md, behavioral-health.md |
| Is the crisis line available 24 hours a day? | behavioral-health.md | 2 | yes | telehealth-policy.md, behavioral-health.md, behavioral-health.md |

## Reproduce

```bash
pip install -r requirements-eval.txt
python scripts/eval_retrieval_methods.py
```
