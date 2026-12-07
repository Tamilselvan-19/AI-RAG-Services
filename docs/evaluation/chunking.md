# Chunk-size and overlap experiment

- Run (UTC): 2026-12-07T16:18:35+00:00
- Mode: `offline-retrieval` (no LLM, no network, no web fallback)
- Corpus: 8 synthetic healthcare policy documents
- Gold set: 50 questions (40 RAG, 10 direct)
- Retrieval held fixed: production TF-IDF + coverage boost
- Overlap: 0 words (without) or 12 words (with)

| Chunk words | Overlap | Chunks | Recall@1 | Recall@3 | Recall@5 | MRR | nDCG@5 | Passage@5 | Route acc. |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 30 | 0 | 78 | 0.925 | 1.000 | 1.000 | 0.963 | 0.972 | 0.700 | 0.960 |
| 30 | 12 | 121 | 0.950 | 1.000 | 1.000 | 0.971 | 0.978 | 0.975 | 1.000 |
| 60 | 0 | 41 | 0.975 | 1.000 | 1.000 | 0.988 | 0.991 | 0.875 | 0.960 |
| 60 | 12 | 47 | 0.950 | 1.000 | 1.000 | 0.975 | 0.982 | 1.000 | 0.980 |
| 120 | 0 | 24 | 0.975 | 1.000 | 1.000 | 0.988 | 0.991 | 0.925 | 0.960 |
| 120 | 12 | 24 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.980 |
| 200 | 0 | 16 | 0.975 | 1.000 | 1.000 | 0.988 | 0.991 | 1.000 | 0.980 |
| 200 | 12 | 16 | 0.975 | 1.000 | 1.000 | 0.988 | 0.991 | 1.000 | 0.980 |

Best by nDCG@5/MRR/Recall@1: **120 words, 12 overlap** (nDCG@5 1.000, MRR 1.000, Recall@1 1.000).

The previous default was 60/12. It is shown in the fourth row. 120/12 was the only config that reached perfect source retrieval and passage retrieval on this gold set, so `VectorStore` now defaults to 120 words with 12 words of overlap. The gold set is small and synthetic, so this is a directional decision, not a statistical claim; the 60/12 baseline remains reproducible with `--chunk-words 60`.

The 30/0 config is the clearest failure mode: 70% passage recall and 96% route accuracy. Small chunks without overlap split evidence sentences and produce noisier route decisions.

## Reproduce

```bash
python scripts/eval_chunking.py
```
