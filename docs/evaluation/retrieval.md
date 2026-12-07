# Retrieval and route-classification evaluation

Baseline run: **2026-12-07** UTC.

- Mode: `offline-retrieval` (no LLM, no network, no web fallback)
- Corpus: 8 synthetic healthcare payer-policy documents (see `evaluation/corpus/healthcare/`)
- Gold set: 50 questions: 40 `RAG_QUERY` and 10 `DIRECT_LLM`
- Each RAG question has a source document and an evidence phrase
- Chunking: production chunker, 60 words, 12 words overlap
- Retrieval: production TF-IDF plus content-word coverage boost (`tfidf`)
- Run command: `python scripts/eval_retrieval.py --method tfidf --chunk-words 60 --overlap-words 12`

## Results

| Method | Recall@1 | Recall@3 | Recall@5 | MRR | nDCG@5 | Passage@5 |
|---|---:|---:|---:|---:|---:|---:|
| tfidf | 0.950 | 1.000 | 1.000 | 0.975 | 0.982 | 1.000 |

Source-level relevance is the first retrieved chunk from the correct source in the top 5. `Passage@5` also checks whether the labeled evidence phrase appears in a retrieved chunk (at least 80% content-token overlap). `nDCG@5` uses binary relevance and one relevant source per question.

## Route classification

| Route | Precision | Recall | TP | FP | FN |
|---|---:|---:|---:|---:|---:|
| RAG_QUERY | 0.976 | 1.000 | 40 | 1 | 0 |
| DIRECT_LLM | 1.000 | 0.900 | 9 | 0 | 1 |

Accuracy: **0.980** across 50 questions.

The one route error is "Who was the first person on the Moon?" It is a direct question, but the classifier found 0.67 content-word coverage in a healthcare chunk and routed it to retrieval. That is a real false positive from the 50% coverage rule; see `docs/failure-analysis.md`.

## Top-1 retrieval misses

The source is still in the top 5 for both, so recall@5 stays at 1.0:

| Question | Gold source | Rank | Top retrieved source |
|---|---|---:|---|
| What is the copay for behavioral health telehealth visits? | `telehealth-policy.md` | 2 | `behavioral-health.md` |
| How quickly must a routine telehealth appointment be offered? | `telehealth-policy.md` | 2 | `behavioral-health.md` |

These are caused by the behavioral-health document also discussing telehealth. The hybrid experiment tests whether BM25 and dense retrieval separate the two policies.

## Reproduce

```bash
pip install -r requirements.txt -r requirements-eval.txt
python scripts/eval_retrieval.py --method tfidf --chunk-words 60 --overlap-words 12
```

The run writes Markdown and JSON under `reports/` by default. `WEB_FALLBACK` is irrelevant here because this harness never calls an LLM or the web; it is recorded as `false` in the JSON anyway.
