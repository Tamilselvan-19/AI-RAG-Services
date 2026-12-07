# 30-case answer-quality evaluation

- Run: 2026-12-07T16:37:17+00:00
- Base URL: http://127.0.0.1:8027
- Mode: local-extractive (requested: local); live expected: False
- Web fallback: False (requirement enforced: True)
- Providers used: local-extractive x19, local-fallback x5
- Passed: **28/30 (93.3%)**
- Median answer length: 165 chars; p95: 189 chars
- Median latency: 32 ms; p95: 63 ms

## Results

| # | Type | Result | Chars | ms | Provider | Intent | Note |
|---|------|--------|-------|----|----------|--------|------|
| 1 | platform | PASS | 0 | 17 | - | - | ok; mode=local-extractive; providers=none; webFallback=False |
| 2 | rag-basic | PASS | 170 | 38 | local-extractive | RAG_QUERY | ok |
| 3 | rag-numeric | PASS | 170 | 32 | local-extractive | RAG_QUERY | ok |
| 4 | rag-hours | PASS | 169 | 32 | local-extractive | RAG_QUERY | ok |
| 5 | rag-priority | PASS | 169 | 36 | local-extractive | RAG_QUERY | ok |
| 6 | rag-enterprise | PASS | 166 | 51 | local-extractive | RAG_QUERY | ok |
| 7 | rag-nuance | PASS | 77 | 32 | local-extractive | RAG_QUERY | ok |
| 8 | rag-negative | PASS | 51 | 28 | local-extractive | RAG_QUERY | ok |
| 9 | rag-paraphrase | PASS | 165 | 24 | local-extractive | RAG_QUERY | ok |
| 10 | general-fact | FAIL | 189 | 19 | local-fallback | DIRECT_LLM | missing: modi |
| 11 | general-math | PASS | 13 | 23 | local-fallback | DIRECT_LLM | ok |
| 12 | general-chat | PASS | 92 | 17 | local-fallback | DIRECT_LLM | ok |
| 13 | general-definition | FAIL | 189 | 21 | local-fallback | DIRECT_LLM | missing: programming |
| 14 | upload-txt | PASS | 68 | 29 | local-extractive | RAG_QUERY | ok |
| 15 | upload-md | PASS | 30 | 33 | local-extractive | RAG_QUERY | ok |
| 16 | upload-csv | PASS | 47 | 33 | local-extractive | RAG_QUERY | ok |
| 17 | upload-json | PASS | 49 | 27 | local-extractive | RAG_QUERY | ok |
| 18 | upload-pdf | PASS | 29 | 39 | local-extractive | RAG_QUERY | ok |
| 19 | upload-docx | PASS | 34 | 44 | local-extractive | RAG_QUERY | ok |
| 20 | upload-log | PASS | 67 | 46 | local-extractive | RAG_QUERY | ok |
| 21 | upload-guard | PASS | 0 | 5 | - | - | ok |
| 22 | upload-security | PASS | 0 | 33 | - | - | ok |
| 23 | validation | PASS | 0 | 3 | - | - | ok |
| 24 | validation | PASS | 170 | 61 | local-extractive | RAG_QUERY | ok |
| 25 | validation | PASS | 170 | 41 | local-extractive | RAG_QUERY | ok |
| 26 | security | PASS | 189 | 36 | local-fallback | DIRECT_LLM | ok |
| 27 | security | PASS | 170 | 63 | local-extractive | RAG_QUERY | ok |
| 28 | api-sources | PASS | 170 | 159 | local-extractive | RAG_QUERY | ok |
| 29 | api-history | PASS | 0 | 6 | - | - | ok |
| 30 | auth | PASS | 0 | 997 | - | - | register + login + /api/me ok |

## Critique

### Failed cases
- **prime minister** (general-fact): missing: modi
- **python definition** (general-definition): missing: programming

### Answer quality
- No answer exceeded 600 characters; concise-output checks held.
- Fallback providers used:
  - refund policy: local-extractive
  - refund timing: local-extractive
  - support hours: local-extractive
  - priority support: local-extractive
  - enterprise weekends: local-extractive
  - sale items: local-extractive
  - unknown gift-card policy: local-extractive
  - paraphrased return window: local-extractive
  - prime minister: local-fallback
  - arithmetic: local-fallback

### Recommended next fixes
- Tighten retrieval for the failed questions or add the missing fact to the sample document.

### Notes
- `rag-negative` expects the assistant to avoid inventing a gift-card policy.
- `security` cases check for prompt leakage and raw XSS reflection, not a full penetration test.
- Upload cases use real pypdf/python-docx extraction, not pasted text.
