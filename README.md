# RoboMind

An AI knowledge assistant for technical documents. Upload manuals, datasheets and procedures (PDF, Word, text), ask
questions in **English or French**, and get answers that point to the exact document and page they came from.

React + TypeScript + Tailwind front end · FastAPI back end · LangGraph multi-agent workflow · ChromaDB hybrid retrieval
(+ reranking) · Groq / Anthropic / any OpenAI-compatible LLM.

| Dashboard | AI Assistant |
|---|---|
| Real statistics, recent activity, quick actions | Streaming answers, clickable citations, source cards, live agent steps |

Pages: **Dashboard · My Documents · AI Assistant · Activity · Settings** (light/dark, EN/FR, responsive from phone to desktop).
Ordinary users never see model names, embeddings, scores or stack traces; every error is a short, human message.

## Run it

### Docker (recommended)
```bash
cp .env.example .env        # add at least one AI key (see below) and, on any shared server, ACCESS_CODE
docker compose up --build   # open http://localhost:8000
```
Data (documents, index, conversations, downloaded models) lives in the `robomind-data` volume.

### Local development
```bash
# backend (Python 3.11+)
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env
uvicorn app.api.main:app --reload --port 8000

# frontend (Node 20+), in another terminal
cd web && npm ci && npm run dev        # http://localhost:5173 (proxies /api to :8000)
```
Production without Docker: `cd web && npm ci && npm run build`, then run `uvicorn app.api.main:app --host 0.0.0.0 --port 8000`;
FastAPI serves the built app from `web/dist` on the same port.

### Configuration (`.env`, see `.env.example`)
| Variable | Purpose |
|---|---|
| `GEMINI_API_KEY`, `_2`, `_3` + `GEMINI_MODEL`, `_2`, `_3` | three Gemini keys/models used as backups for each other |
| `OPENROUTER_API_KEY`, `OPENROUTER_MODEL` / `MISTRAL_API_KEY`, `MISTRAL_MODEL` / `GROQ_API_KEY`, `GROQ_MODEL` | further fallbacks |
| `LLM_CHAIN` | order tried (default `gemini,gemini_2,gemini_3,openrouter,mistral,groq`). A provider that is rate-limited or failing is skipped for 60 s and the next one answers; providers without a key are ignored |
| `LLM_PROVIDER` / `LLM_API_KEY` / `LLM_MODEL` / `LLM_BASE_URL` | optional single custom provider tried first (`anthropic`, OpenAI-compatible, Ollama…) |
| `ACCESS_CODE` | If set, the app asks for this code. **Set it on any internet-facing deployment** (there are no per-user accounts) |
| `DATA_DIR`, `MAX_UPLOAD_MB` | storage location, per-file size limit |
| `EMBEDDING_*`, `RERANKER_*` | retrieval models; `auto` uses Sentence Transformers + a multilingual cross-encoder when installed, else an offline fallback |

The assistant can be used **without any document** (it answers from general knowledge and says so) and with no AI key at all it works in **basic mode**: answers quote the best-matching passages directly (the UI says so, in plain words).

## How it works
Upload → text extraction → structure-aware chunking → embeddings → ChromaDB. A question goes through a LangGraph workflow:
**Supervisor** (language, follow-ups, routing) → **RAG** (dense + BM25 → rank fusion → rerank; abstains if evidence is weak) →
**Analysis** (only for troubleshooting/comparison questions) → **Technical** (writes the cited answer, streamed token by token) →
**Verification** (checks each statement against its cited passage, every number, and that cited passages come from the right
product; can send the answer back for one rewrite). The UI shows this as a simple, plain-language timeline. Diagrams: [`docs/architecture.md`](docs/architecture.md).

Notable behaviours: asking about an identifier that appears in no document (e.g. `M10`) is called out instead of silently answering with `M8`;
questions answered from the wrong product's manual are rejected by the verifier; follow-ups ("and for M6?") inherit context only from questions that were actually answered.

## Tests & checks
```bash
pytest -q                          # 47 backend tests
cd web && npm run typecheck        # strict TypeScript
cd web && npm test                 # 14 frontend unit/component tests
cd web && npm run build            # production build
scripts/e2e.sh                     # real headless-Chrome end-to-end run against the production build
python -m app.evaluation.run_eval  # retrieval/answer evaluation -> docs/evaluation_report.md
```

## What was verified (and what was not)
| Area | Status |
|---|---|
| Upload → background indexing → Ready/Failed status, search, delete, citations, history, activity, settings, auth, error hygiene | ✅ backend tests + **real Chromium E2E (25 checks, desktop/tablet/mobile, light/dark, EN/FR, zero console errors)** |
| Token streaming (SSE), Groq-protocol requests, citation chips after streaming | ✅ verified against a **local OpenAI-compatible stub** (`tests/fake_llm_server.py`) in tests and in the browser |
| **Real Groq / Anthropic / OpenAI responses** | ⚠️ **never called** — the build sandbox has no access to those APIs. The request/stream code follows the documented OpenAI-compatible protocol, but answer *quality* with a real model is unmeasured. Run one real question before go-live. |
| Sentence-Transformers embeddings & cross-encoder reranker | ⚠️ implemented, never executed (models not downloadable in the sandbox). All tests/evaluation use the offline hashing embedder + lexical reranker |
| Docker image / compose | ⚠️ **not built** (no Docker in the sandbox). The Dockerfile's steps were exercised separately (`npm run build`, requirements dry-run); first build may need small fixes |
| Evaluation | Tiny corpus (3 docs), heuristics tuned on the same questions → optimistic; read the caveats in [`docs/evaluation_report.md`](docs/evaluation_report.md) |
| Scanned PDFs (no OCR), multi-user accounts, rate limiting, HTTPS termination | ❌ not included. Put the app behind a reverse proxy (TLS, rate limits) and set `ACCESS_CODE` |

## Project layout
```
app/            FastAPI app, services, agents (LangGraph), RAG (chunking, store, retrieval, rerank), LLM client, evaluation
web/            React + TypeScript + Tailwind app (src/pages, src/components, src/lib), e2e/ browser tests
tests/          backend tests, fake_llm_server.py (OpenAI-compatible stub, tests only)
data/           sample_docs (fictional RA-200 / NavBot / SM-40 manuals + a French JetArm datasheet, generated by `web/e2e/make-sample-pdf.mjs`), evaluation set
scripts/e2e.sh  one-command browser end-to-end run
```
API reference (interactive): `/api/docs` when running. The web app uses `/api/documents`, `/api/chat/stream`, `/api/conversations`,
`/api/activity`, `/api/stats`, `/api/settings`; `/api/collections*`, `/api/graph`, `/api/evaluation/*` are maintenance endpoints.

## Upgrading from the Streamlit version
The Streamlit UI was removed. API routes moved under `/api`. Existing data directories keep working: previously indexed documents appear in
My Documents automatically. If you change the embedding model, re-upload documents (the app refuses to mix embedders).
