# 🧠 AI-RAG-Services — Python RAG Service

AI-RAG-Services is an all-Python RAG service built with **FastAPI**. It preserves the product behavior of the original Spring Boot version — intent routing, document ingestion, grounded retrieval, JWT auth, chat history, and a built-in dashboard — while running as one lightweight deployable service (organized into modules, not separate microservices) that deploys cleanly on Render's free tier. Production retrieval is SQLite-backed **keyword/TF-IDF retrieval**, not a vector database; dense embeddings and reranking were evaluated as experiments (below) but are not in the runtime image.

> **🚀 Live demo:** [ai-powered-rag-microservices-platform.onrender.com](https://ai-powered-rag-microservices-platform.onrender.com)
>
> The free Render instance may take up to 50 seconds to wake after inactivity.

> No expired or scraped API keys are included. The app works immediately in **local grounded mode** (TF-IDF retrieval + extractive answers). Add your own fresh provider key or an OpenCode server URL to enable generative LLM answers.

## 📏 Measured results (Python service)

Gold set: 50 questions (40 `RAG_QUERY`, 10 `DIRECT_LLM`) over 8 synthetic healthcare payer-policy documents. Each RAG question labels the source document and evidence phrase. These are small, synthetic measurements — directional, not production benchmarks. I make no claim that the live demo has real users.

| Run | Mode / provider | Headline result |
|---|---|---|
| Retrieval gold set, production TF-IDF @ 120 words / 12 overlap | `offline-retrieval`, no LLM/web | Recall@1 **1.000**, Recall@3 1.000, Recall@5 1.000, MRR 1.000, nDCG@5 1.000, Passage@5 1.000 |
| Retrieval gold set, previous default @ 60/12 | `offline-retrieval`, no LLM/web | Recall@1 0.950, Recall@3 1.000, Recall@5 1.000, MRR 0.975, nDCG@5 0.982, Passage@5 1.000 |
| Route classification @ current 0.20 cosine / 0.50 coverage | `offline-retrieval` | Accuracy **0.980**; RAG_QUERY P 0.976 / R 1.000; DIRECT_LLM P 1.000 / R 0.900 |
| Chunk grid 30/60/120/200 × overlap 0/12 | `offline-retrieval` | 120/12 was the only perfect config; 30/0 was worst (Passage@5 0.700, route acc. 0.960) |
| Retrieval methods @ 120/12 | `offline-retrieval` | TF-IDF and hybrid RRF tied perfect; BM25 R@1 0.975; dense MiniLM R@1 0.925; hybrid+cross-encoder R@1 0.950 |
| Intent threshold sweep | `offline-retrieval` | Current 0.20/0.50: RAG F1 0.988. Best grid point 0.10/0.70: F1 1.000 on 50 labels — not adopted (would overfit 10 direct examples) |
| OCR on 3 generated scanned pages | `offline-ocr` | `pypdf`: 0 chars/page. RapidOCR: mean char similarity **0.997**, word accuracy **0.967** (one real miss: “40” → “4”) |
| Answer cap, local extractive | `offline-local` (`local-extractive`) | 0/40 answers over 700 chars; 0/40 truncated by the cap |
| Answer cap, verbose stress test | synthetic context-dump candidate, not a live LLM | 40/40 over cap; 10/40 lost the gold fact after `clean_answer(700)` |
| 30-case HTTP smoke test, local reproducible | `local-extractive`, `WEB_FALLBACK=false` | **28/30 passed** (general-knowledge cases need a live LLM by design) — `docs/evaluation/local-30-case.md` |
| 30-case HTTP smoke test, historical live | live providers (`groq`), `webFallback=True` | 30/30 passed, but **not reproducible** as an eval because web fallback was enabled — kept only as history in `docs/evaluation/live-30-case.md` |

Details: [`docs/evaluation/retrieval.md`](docs/evaluation/retrieval.md) · [`docs/evaluation/chunking.md`](docs/evaluation/chunking.md) · [`docs/evaluation/threshold-sweep.md`](docs/evaluation/threshold-sweep.md) · [`docs/evaluation/retrieval-methods.md`](docs/evaluation/retrieval-methods.md) · [`docs/evaluation/ocr.md`](docs/evaluation/ocr.md) · [`docs/evaluation/answer-cap.md`](docs/evaluation/answer-cap.md) · [`docs/failure-analysis.md`](docs/failure-analysis.md)

[Live Demo](https://ai-powered-rag-microservices-platform.onrender.com) · [Features](#-features) · [Architecture](#-architecture) · [Quick Start](#-quick-start) · [API Reference](#-api-reference) · [Configuration](#-configuration) · [Deployment](#-deployment)

---

## 📌 Overview

- **Smart intent routing** — general questions go straight to the LLM; document questions are routed to retrieval only when similarity clears a floor.
- **No-key retrieval** — documents are chunked and searched locally with SQLite-backed TF-IDF (word + character n-grams). No embedding API key and no 90 MB model download.
- **Pluggable LLM router** — Groq, OpenAI, OpenRouter, Mistral, any OpenAI-compatible endpoint, or the **OpenCode agent API**, with retry + circuit-breaker fallback.
- **Works without keys** — if no live provider is configured, RAG answers are composed extractively from the best matching document sentences.
- **Concise, readable answers** - prompts cap answers at 70 words, provider output is normalized and hard-capped, and the dashboard renders basic Markdown (bold, lists, code) with source chips.
- **JWT auth** - register/login issue HS256 JWTs; passwords are hashed with PBKDF2-HMAC-SHA256.
- **Chat history + events** — conversations are persisted in SQLite; `document.ingested` and `query.processed` events are recorded and exposed at `/api/events` (Kafka replaced by a DB event log for single-service deploys).
- **Built-in dashboard** — the same chat / ingest / history UI concept, now in `app/static/index.html` with relative API URLs (works locally and deployed).

---

## ✨ Features

| Feature | Details |
|---|---|
| 🎯 Intent classification | Regex + keyword rules first, lexical fallback (TF-IDF cosine floor 0.20 or ≥50% content-word coverage) |
| 📚 Document ingestion | Pasted text **and file uploads** (TXT/Markdown/PDF/DOCX/CSV/JSON/LOG via open-source pypdf + python-docx; scanned PDF/image OCR via optional `requirements-ocr.txt`), 120-word chunking with 12-word overlap |
| 🔎 Keyword retrieval | SQLite TF-IDF store (production), top-K context assembly with source scores. Dense/MiniLM, hybrid RRF, and cross-encoder reranking were offline experiments only — see measured results |
| 🤖 LLM routing | OpenAI-compatible providers + OpenCode `/api/experimental/generate/text` + no-key DuckDuckGo/Wikipedia fallback for general questions |
| 🛡️ Resilience | 2 retries per provider + simple circuit breaker + local fallback |
| 🔐 JWT auth | Stateless tokens, `/api/me`, optional `REQUIRE_AUTH=true` |
| 💬 Conversation history | Per-`conversationId` history in SQLite |
| 🌐 REST API | Query, chat, ingest, retrieval test, classify test, providers, events |
| 🖥️ Web UI | Tabbed dashboard served by FastAPI at `/` |

---

## 🏗️ Architecture

```
Client / Dashboard
        │  REST
        ▼
┌──────────────────────────────┐
│ FastAPI app (app/main.py)    │
│  auth · ingest · query · chat│
└──────┬───────────────┬───────┘
       ▼               ▼
IntentClassifier   VectorStore (SQLite TF-IDF)
 rules + semantic  chunk → cosine → top-K
       │               │
       └──────┬────────┘
              ▼
        LlmRouterService
 generic/Groq/OpenRouter/Mistral/OpenAI/OpenCode
              │  on failure
              ▼
   local-extractive / local-fallback
```

The code is organized as cooperating Python modules (`app/intent.py`, `app/vectorstore.py`, `app/llm.py`, `app/security.py`, `app/db.py`) composed into **one deployable web service** — not separate microservices. That keeps the Render free-tier deploy simple while preserving clear boundaries you can split into separate services later. The legacy Java/Spring Boot + Kafka implementation is preserved under `legacy/java-springboot/` for reference; the Python results above are the current project results.

---

## ⚡ Quick Start

### Prerequisites

- Python 3.12+ (3.13 also works)
- pip

### 1. Clone and install

```bash
git clone https://github.com/Tamilselvan-19/AI-RAG-Services.git
cd AI-RAG-Services
python -m venv .venv
# Windows: .venv\Scripts\activate   |   macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
```

### 2. (Optional) configure a live LLM

Copy `.env.example` values into your shell environment. **Use only your own fresh keys.**

Recommended free-tier option: create a Groq key at <https://console.groq.com>, then:

```bash
# PowerShell
$env:GROQ_API_KEY="gsk_..."
# bash
export GROQ_API_KEY="gsk_..."
```

Or use OpenCode locally (see [OpenCode API](#-opencode-agent-api)).

With no key set, the app still runs and answers document questions from retrieved context.

### 3. Run

```bash
python serve.py
# or: uvicorn app.main:app --reload --port 8000
```

Open <http://localhost:8000>. Click **Load Sample Docs**, then ask: *“What is our refund policy?”*

### Docker

```bash
docker compose up --build
```

---

## 🌐 API Reference

### `POST /api/query`
Main entry point: classify → retrieve if needed → generate → save history → record event.

```bash
curl -X POST http://localhost:8000/api/query \
  -H "Content-Type: application/json" \
  -d '{"query":"What is our refund policy?","conversationId":"conv-1"}'
```

```json
{
  "answer": "Our refund policy allows returns within 14 days of purchase...",
  "intentUsed": "RAG_QUERY",
  "providerUsed": "local-extractive",
  "fallbackTriggered": true,
  "conversationId": "conv-1",
  "sources": [{"sourceId": "refund-policy.txt", "score": 0.81, "excerpt": "..."}]
}
```

### `POST /api/chat`
Dashboard-friendly endpoint: `{ "message": "...", "conversationId": "..." }` → `{ "response", "intent", "provider", ... }`.

### `POST /api/ingest`

```bash
curl -X POST http://localhost:8000/api/ingest \
  -H "Content-Type: application/json" \
  -d '{"content":"Returns are accepted within 14 days...","sourceId":"refund-policy.txt"}'
```

### `POST /api/ingest/file` (multipart file upload)

```bash
curl -X POST http://localhost:8000/api/ingest/file \
  -F "file=@refund-policy.pdf" \
  -F "sourceId=refund-policy.pdf"
```

Supported: `.txt`, `.md`, `.markdown`, `.csv`, `.json`, `.log`, `.pdf` (pypdf; scanned/image-only PDFs fall back to OCR when the optional extras in `requirements-ocr.txt` are installed), `.docx` (python-docx), and images (`.png/.jpg/.jpeg/.tif/.tiff/.bmp/.webp`, OCR). `sourceId` is optional — the filename is used by default. Max size is controlled by `MAX_UPLOAD_MB` (default 10). The dashboard's **📎 Add Files** button uploads one or more files through this endpoint.

### Other endpoints

| Endpoint | Description |
|---|---|
| `POST /api/auth/register` / `POST /api/auth/login` | Issue JWT (`{token, accessToken, username}`) |
| `GET /api/me` | Current user from Bearer token |
| `GET /api/query/history/{conversationId}` | Conversation history |
| `GET /api/query/test-retrieval?query=...` | Raw retrieved context (plain text) |
| `GET /api/test/classify?query=...` | `RAG_QUERY` or `DIRECT_LLM` |
| `GET /api/documents` | Chunk counts per source |
| `GET /api/events` | Recent `document.ingested` / `query.processed` events |
| `GET /api/providers` | Configured live providers (names/models only, never keys) |
| `POST /api/demo/seed` | Load sample refund/support documents |
| `GET /api/health`, `GET /api/ping` | Health checks (`pong`) |

Request bodies also accept snake_case aliases (`source_id`, `conversation_id`) and shorthand fields (`message`/`question` for `query`).

---

## 🔑 Configuration

| Environment variable | Purpose |
|---|---|
| `JWT_SECRET` | HS256 signing secret. Env-based startup refuses placeholder/short (<32 char) values; when unset it warns and uses an ephemeral per-process secret (local demos only) |
| `DATABASE_PATH` | SQLite file path (default `data/app.db`; Render uses `/tmp/ai-rag.db`) |
| `REQUIRE_AUTH` | `true` to require Bearer tokens for query/ingest/chat (local demo default is `false`; the bundled UI has no auth flow yet, so I did not force this on the public demo) |
| `SEED_DEMO_DATA` | `true` to preload sample documents when the store is empty |
| `MAX_UPLOAD_MB` | Max uploaded file size for `/api/ingest/file` (default `10`) |
| `MAX_ANSWER_CHARS` | Hard cap for generated answers (default `700`) |
| `LLM_MAX_TOKENS` | Provider completion cap (default `512`) |
| `WEB_FALLBACK` | No-key DuckDuckGo/Wikipedia answers for general questions when no LLM provider is set (default `true`; set `false` for reproducible evals — `scripts/eval_30.py` fails health when this is `true` unless explicitly overridden) |
| `ALLOWED_ORIGINS` | CORS origins (local default `*`; on Render, when unset, defaults to `RENDER_EXTERNAL_URL`) |
| `LLM_PROVIDER_PRIORITY` | Provider order, e.g. `groq,openrouter,opencode` |
| `GROQ_API_KEY`, `GROQ_MODEL` | Groq (default model `openai/gpt-oss-20b` — verified in Groq docs) |
| `OPENAI_API_KEY`, `OPENAI_MODEL` | OpenAI (default `gpt-4o-mini`) |
| `GEMINI_API_KEY`, `GEMINI_MODEL` | Google Gemini via its OpenAI-compatible endpoint (default `gemini-3.5-flash-lite` — verified as a stable model ID in Google's Gemini API docs) |
| `SAMBANOVA_API_KEY`, `SAMBANOVA_MODEL` | SambaNova (default `Meta-Llama-3.1-8B-Instruct`) |
| `COHERE_API_KEY`, `COHERE_MODEL` | Cohere v2 chat (default `command-a-08-2025`) |
| `OPENROUTER_API_KEY`, `OPENROUTER_MODEL` | OpenRouter |
| `MISTRAL_API_KEY`, `MISTRAL_MODEL` | Mistral |
| `LLM_BASE_URL`, `LLM_MODEL`, `LLM_API_KEY` | Any other OpenAI-compatible endpoint |
| `OPENCODE_BASE_URL`, `OPENCODE_TOKEN`, `OPENCODE_MODEL_REF` | OpenCode agent API (below) |

Provider keys are read only from the environment — never commit them. If a key is expired/revoked, that provider fails fast and the router falls through to the next provider or local mode.

### 🤖 OpenCode agent API

The router can call a running OpenCode server using the stateless generation endpoint:

- `POST {OPENCODE_BASE_URL}/api/experimental/generate/text`
- Body: `{ "prompt": "...", "model": {"providerID": "...", "id": "..."} }` (model optional)
- Response text is read from `data.text`.

Local example:

```bash
opencode serve --port 4096
export OPENCODE_BASE_URL=http://localhost:4096
# optional: OPENCODE_MODEL_REF=openai/gpt-5-codex  (providerID/modelID)
```

Note: a deployed service cannot reach your laptop's OpenCode server. For public deploys, either host an authenticated OpenCode server reachable over HTTPS or set a normal provider key such as `GROQ_API_KEY`.

---

## 🚀 Deployment

### Render (included)

**Live deployment:** [https://ai-powered-rag-microservices-platform.onrender.com](https://ai-powered-rag-microservices-platform.onrender.com)

`render.yaml` defines a free Python web service:

- Build: `pip install -r requirements.txt`
- Start: `python serve.py`
- Health check: `/api/health`
- Seeds demo documents on first boot (`SEED_DEMO_DATA=true`)

Deploy via **New → Blueprint** and select this repository, or create a Web Service manually with the commands above. To enable generative answers, add `GROQ_API_KEY` (or another provider key) under the service's **Environment** tab — do not put keys in `render.yaml`.

> The free instance spins down when idle and its `/tmp` database resets on restart/redeploy. Ingest your documents again after a reset, or move to a paid plan with a persistent disk for durable storage.

### Docker

```bash
docker build -t ai-rag-platform .
docker run -p 8000:8000 -e GROQ_API_KEY=... ai-rag-platform
```

---

## 🧪 Testing

```bash
pip install -r requirements-dev.txt
pytest
```

The suite covers auth, config/JWT startup validation, text + file ingestion (TXT/Markdown/CSV/JSON/LOG/PDF/DOCX and OCR when extras are installed), retrieval, the labeled evaluation gold set, intent routing, chat history, chunking, upload limits, provider wiring (Groq/Gemini/OpenRouter/SambaNova/Cohere/OpenCode), no-key web fallback (DuckDuckGo/Wikipedia), provider-failure fallback, and answer-quality cases (concise output, Markdown cleanup, heading-aware extractive selection, source ranking, missing-subpolicy refusal, camelCase/synonym retrieval, HTML/XSS input sanitization, prompt-injection/XSS handling, and history persistence).

### Labeled retrieval evaluation (offline, reproducible)

```bash
pip install -r requirements-eval.txt   # fastembed/numpy for dense + reranker experiments
python scripts/eval_retrieval.py --method tfidf --chunk-words 120 --overlap-words 12
python scripts/eval_chunking.py
python scripts/eval_threshold.py
python scripts/eval_retrieval_methods.py
python scripts/eval_answer_cap.py
pip install -r requirements-ocr.txt    # optional, for scanned-PDF OCR
python scripts/eval_ocr.py
```

These runs never call a live LLM or the web (`WEB_FALLBACK=false` is recorded in their JSON). Results and failure cases are summarized at the top of this README and detailed under `docs/evaluation/` and `docs/failure-analysis.md`.

### 30-case end-to-end evaluation

With the app running, run the varied HTTP smoke suite. For a reproducible local run, start the server with `WEB_FALLBACK=false` and no provider keys:

```bash
python scripts/eval_30.py --base-url http://127.0.0.1:8027 --mode local
# deployed, expecting live answers (server must also have WEB_FALLBACK=false):
python scripts/eval_30.py --base-url https://your-service.onrender.com --mode live
```

It checks RAG facts, numeric answers, paraphrases, unknown questions, general knowledge, math, upload parsers, upload guards, path traversal, validation, prompt injection, XSS reflection, sources, history, and auth. It records the actual health mode and per-case providers in Markdown + JSON under `reports/`. The reproducible local result is **28/30** (`docs/evaluation/local-30-case.md`); the older live report had `webFallback=True` and is kept only as history.

---

## 📁 Project Structure

```
AI-RAG-Services/
├── app/
│   ├── main.py          # FastAPI app + routes (auth, ingest, query, chat)
│   ├── intent.py        # Intent classifier (rules + lexical fallback)
│   ├── vectorstore.py   # Chunking + SQLite TF-IDF keyword search
│   ├── llm.py           # Provider router (Groq/OpenAI/OpenCode/local)
│   ├── file_ingest.py   # Upload extraction (pypdf + python-docx; OCR optional)
│   ├── security.py      # PBKDF2 passwords + JWT
│   ├── db.py            # SQLite users/chunks/chat/events
│   ├── schemas.py       # Request models with aliases
│   └── static/index.html# Built-in dashboard
├── evaluation/          # Labeled healthcare gold set + offline metrics harness
│   ├── corpus/healthcare/
│   └── gold/healthcare_questions.jsonl
├── scripts/
│   ├── eval_30.py       # 30-case HTTP smoke evaluation (mode/provider aware)
│   ├── eval_retrieval.py
│   ├── eval_chunking.py
│   ├── eval_threshold.py
│   ├── eval_retrieval_methods.py
│   ├── eval_answer_cap.py
│   └── eval_ocr.py
├── tests/
├── docs/
│   ├── evaluation/      # Measured results (retrieval, chunking, OCR, caps, local/live)
│   ├── failure-analysis.md
│   ├── screenshots/     # UI reference screenshot
│   └── legacy-java.md   # Original Java implementation reference
├── legacy/
│   └── java-springboot/ # Original Java/Spring Boot + Kafka implementation
├── serve.py             # Production entry point (reads $PORT)
├── requirements.txt
├── requirements-dev.txt
├── requirements-eval.txt  # Optional: fastembed/numpy for dense/reranker experiments
├── requirements-ocr.txt   # Optional: pymupdf + RapidOCR for scanned PDFs/images
├── .env.example
├── render.yaml
├── Dockerfile
└── docker-compose.yml
```

The previous Java/Spring Boot implementation — including Kafka, embedding, and vector-store configuration — is preserved in the [original repository's history](https://github.com/Tamilselvan-19/AI-Powered-RAG-Microservices-Platform/commit/abc3c82) and copied here under `legacy/java-springboot/` as a reference only; see [`docs/legacy-java.md`](docs/legacy-java.md). The Python results at the top of this README are the current project results.

---

## ⚠️ Disclaimer

Educational/demo project. SQLite storage and public demo endpoints are not production hardening. The app refuses placeholder/short `JWT_SECRET` values from the environment and restricts CORS to the Render origin when `ALLOWED_ORIGINS` is unset on Render, but you should still set a strong `JWT_SECRET`, enable `REQUIRE_AUTH` for non-demo deployments (the bundled UI has no auth flow yet), restrict `ALLOWED_ORIGINS`, and use persistent storage before handling sensitive data. The live demo is a demo deployment; no real-user usage is claimed for it.

## 👤 Author

**Tamilselvan** — [@Tamilselvan-19](https://github.com/Tamilselvan-19)

<sub>Built with ❤️ using Python · FastAPI · SQLite · JWT · OpenCode-ready LLM routing</sub>
