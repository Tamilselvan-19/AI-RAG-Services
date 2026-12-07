# 30-case answer-quality evaluation

> Historical run — not a reproducible eval result. The health line below shows `webFallback=True`, so general answers may have come from the web fallback. Current reproducible results are reported separately by mode in the README results table and `docs/evaluation/local-30-case.md` (`WEB_FALLBACK=false`). `scripts/eval_30.py` now fails the health case when the server reports `webFallback=true` unless explicitly overridden.

- Run: 2026-12-07T07:49:33+00:00
- Base URL: https://ai-powered-rag-microservices-platform.onrender.com
- Mode: live-provider expected
- Passed: **30/30 (100.0%)**
- Median answer length: 54 chars; p95: 278 chars
- Median latency: 946 ms; p95: 1745 ms

## Results

| # | Type | Result | Chars | ms | Provider | Intent | Note |
|---|------|--------|-------|----|----------|--------|------|
| 1 | platform | PASS | 0 | 730 | - | - | ok; providers=groq,gemini; webFallback=True |
| 2 | rag-basic | PASS | 283 | 1745 | groq | RAG_QUERY | ok |
| 3 | rag-numeric | PASS | 78 | 907 | groq | RAG_QUERY | ok |
| 4 | rag-hours | PASS | 205 | 1052 | groq | RAG_QUERY | ok |
| 5 | rag-priority | PASS | 76 | 1209 | groq | RAG_QUERY | ok |
| 6 | rag-enterprise | PASS | 92 | 800 | groq | RAG_QUERY | ok |
| 7 | rag-nuance | PASS | 73 | 833 | groq | RAG_QUERY | ok |
| 8 | rag-negative | PASS | 51 | 911 | groq | RAG_QUERY | ok |
| 9 | rag-paraphrase | PASS | 57 | 1044 | groq | RAG_QUERY | ok |
| 10 | general-fact | PASS | 14 | 1157 | groq | DIRECT_LLM | ok |
| 11 | general-math | PASS | 4 | 779 | groq | DIRECT_LLM | ok |
| 12 | general-chat | PASS | 35 | 820 | groq | DIRECT_LLM | ok |
| 13 | general-definition | PASS | 202 | 928 | groq | DIRECT_LLM | ok |
| 14 | upload-txt | PASS | 37 | 929 | groq | RAG_QUERY | ok |
| 15 | upload-md | PASS | 34 | 1125 | groq | RAG_QUERY | ok |
| 16 | upload-csv | PASS | 46 | 1020 | groq | RAG_QUERY | ok |
| 17 | upload-json | PASS | 33 | 821 | groq | RAG_QUERY | ok |
| 18 | upload-pdf | PASS | 33 | 842 | groq | RAG_QUERY | ok |
| 19 | upload-docx | PASS | 38 | 1021 | groq | RAG_QUERY | ok |
| 20 | upload-log | PASS | 38 | 1134 | groq | RAG_QUERY | ok |
| 21 | upload-guard | PASS | 0 | 504 | - | - | ok |
| 22 | upload-security | PASS | 0 | 413 | - | - | ok |
| 23 | validation | PASS | 0 | 416 | - | - | ok |
| 24 | validation | PASS | 277 | 1536 | groq | RAG_QUERY | ok |
| 25 | validation | PASS | 275 | 2044 | groq | RAG_QUERY | ok |
| 26 | security | PASS | 36 | 1091 | groq | DIRECT_LLM | ok |
| 27 | security | PASS | 278 | 964 | groq | RAG_QUERY | ok |
| 28 | api-sources | PASS | 287 | 1100 | groq | RAG_QUERY | ok |
| 29 | api-history | PASS | 0 | 426 | - | - | ok |
| 30 | auth | PASS | 0 | 2455 | - | - | register + login + /api/me ok |

## Critique

### Failed cases
- None. All 30 checks passed.

### Answer quality
- No answer exceeded 600 characters; concise-output checks held.
- No local/web fallback was used.

### Recommended next fixes
- No systemic issue found; keep the 30-case suite as a smoke test before each deploy.

### Notes
- `rag-negative` expects the assistant to avoid inventing a gift-card policy.
- `security` cases check for prompt leakage and raw XSS reflection, not a full penetration test.
- Upload cases use real pypdf/python-docx extraction, not pasted text.
