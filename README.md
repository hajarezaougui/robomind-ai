<div align="center">

# 🤖 RoboMind AI

**A multi-agent RAG assistant for technical documents.**
Upload manuals and datasheets, ask in English or French, get answers with the exact source and page.

![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![LangGraph](https://img.shields.io/badge/LangGraph-multi--agent-1C3C3C)
![ChromaDB](https://img.shields.io/badge/ChromaDB-vector%20store-FF6F00)
![React](https://img.shields.io/badge/React-TypeScript-61DAFB?logo=react&logoColor=black)
![Docker](https://img.shields.io/badge/Docker-ready-2496ED?logo=docker&logoColor=white)

<img src="docs/img/assistant.png" alt="RoboMind AI assistant with cited answer and source cards" width="860">

</div>

---

## Table of contents
1. [Features](#features)
2. [Quick start](#quick-start)
3. [Configuration](#configuration)
4. [How it works](#how-it-works)
5. [Project structure](#project-structure)
6. [API overview](#api-overview)
7. [Testing](#testing)
8. [Deployment](#deployment)
9. [Project status and limitations](#project-status-and-limitations)
10. [Contributing and license](#contributing-and-license)

## Features

| | |
|---|---|
| 📄 **Documents** | Upload PDF, DOCX or TXT (up to 25 MB). Background indexing with clear Ready / Failed states, search, delete. |
| 💬 **AI Assistant** | Streaming answers, clickable citations with document and page, conversation history, English and French. Works even with no document uploaded (general answer, clearly labelled). |
| 🧠 **Multi-agent workflow** | Supervisor → RAG → Analysis → Technical → Verification, built with LangGraph. |
| 🔎 **Hybrid retrieval** | Dense embeddings + BM25 → rank fusion → reranking. Understands everyday wording ("name", "model", "features", "summary"). |
| ✅ **Answer checking** | Each statement is checked against its cited passage, numbers are verified, and the assistant says so when the documents do not contain the answer. |
| 🛡️ **Provider failover** | Up to 6 AI providers tried in order (3 × Gemini → OpenRouter → Mistral → Groq). A failing or rate-limited provider is skipped automatically. |
| 📊 **Dashboard and Activity** | Real statistics and a plain-language timeline of what the assistant did. |
| 🎨 **Modern UI** | React + TypeScript + Tailwind, light/dark theme, EN/FR interface, responsive from phone to desktop. No technical internals shown to end users. |
| 🔐 **Access control** | Optional `ACCESS_CODE` for shared deployments. API keys live in environment variables only. |
| 🧪 **Evaluation module** | Precision@K, Recall@K, MRR, faithfulness, answer relevance, latency. |

<details>
<summary>More screenshots</summary>

| Citation drawer | Activity | Mobile |
|---|---|---|
| <img src="docs/img/citation.png" width="380"> | <img src="docs/img/activity.png" width="380"> | <img src="docs/img/mobile.png" width="160"> |

</details>

## Quick start

### With Docker (recommended)
```bash
git clone https://github.com/<your-username>/robomind-ai.git
cd robomind-ai
cp .env.example .env          # add at least one AI key, and ACCESS_CODE on any shared server
docker compose up --build     # then open http://localhost:8000
```
Documents, the search index, conversations and downloaded models are stored in the `robomind-data` volume.

### Local development
```bash
# Backend (Python 3.11+)
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env
uvicorn app.api.main:app --reload --port 8000

# Frontend (Node 20+), in a second terminal
cd web && npm ci && npm run dev                         # http://localhost:5173 (proxies /api to :8000)
```
Production without Docker: `cd web && npm ci && npm run build`, then
`uvicorn app.api.main:app --host 0.0.0.0 --port 8000`. FastAPI serves the built UI from `web/dist`.

> No AI key? The app still runs in **basic mode**: answers quote the best-matching passages directly, and the UI says so.

## Configuration

All settings are environment variables (see [`.env.example`](.env.example)). **Never commit your `.env`.**

| Variable | Purpose | Default |
|---|---|---|
| `GEMINI_API_KEY`, `GEMINI_API_KEY_2`, `GEMINI_API_KEY_3` | Three Gemini keys that back each other up | – |
| `GEMINI_MODEL`, `_2`, `_3` | Model used with each Gemini key | `gemini-2.5-flash`, `gemini-2.5-flash-lite`, `gemini-2.0-flash` |
| `OPENROUTER_API_KEY`, `OPENROUTER_MODEL` | OpenRouter fallback | `meta-llama/llama-3.3-70b-instruct:free` |
| `MISTRAL_API_KEY`, `MISTRAL_MODEL` | Mistral fallback | `mistral-small-latest` |
| `GROQ_API_KEY`, `GROQ_MODEL` | Groq fallback | `llama-3.3-70b-versatile` |
| `LLM_CHAIN` | Order in which providers are tried; providers without a key are ignored, a failing one is skipped for 60 s | `gemini,gemini_2,gemini_3,openrouter,mistral,groq` |
| `LLM_PROVIDER`, `LLM_API_KEY`, `LLM_MODEL`, `LLM_BASE_URL` | Optional single custom provider tried first (Anthropic, OpenAI-compatible, Ollama…) | – |
| `ACCESS_CODE` | Users must enter this code. **Set it on any public deployment** (there are no per-user accounts) | empty |
| `DATA_DIR`, `MAX_UPLOAD_MB` | Storage location and upload size limit | `data/store`, `25` |
| `EMBEDDING_BACKEND`, `EMBEDDING_MODEL` | `auto` / `sentence-transformers` / `hashing` (offline fallback) | `auto` |
| `RERANKER_BACKEND`, `RERANKER_MODEL` | `auto` / `cross-encoder` / `lexical` | `auto` |
| `CHUNK_SIZE`, `CHUNK_OVERLAP`, `TOP_K`, `MIN_RELEVANCE` | Retrieval tuning | `900`, `150`, `5`, `0.30` |

## How it works

```mermaid
flowchart LR
    U[Question] --> S[Supervisor<br/>language · follow-ups · routing]
    S -->|small talk| T0[Greeting]
    S -->|no documents| G[General answer]
    S --> R[RAG<br/>dense + BM25 → fusion → rerank]
    R -->|not enough evidence| I[Honest 'not found']
    R --> A[Analysis<br/>troubleshooting / comparison only]
    R --> T[Technical<br/>cited answer, streamed]
    A --> T
    T --> V[Verification<br/>claims · numbers · right product]
    V -->|one rewrite if needed| T
    V --> OUT[Answer + sources + confidence]
```

**Indexing:** upload → text extraction (per page) → structure-aware chunking → embeddings → ChromaDB.

**Answering:**
1. The **Supervisor** detects the language, resolves follow-ups and expands everyday wording into the vocabulary documents use.
2. The **RAG agent** retrieves with dense + BM25 search, fuses and reranks. Broad questions ("summarise", "what is the model") also receive representative passages from each document.
3. The **Technical agent** writes a cited answer, streamed token by token.
4. The **Verification agent** checks every statement and number against its cited passage and rejects answers built from the wrong product's document.

Behaviours worth knowing: asking about an identifier that appears in no document (e.g. `M10`) is called out instead of silently answering with `M8`; follow-ups inherit context only from questions that were actually answered. More detail in [`docs/architecture.md`](docs/architecture.md).

## Project structure

```
robomind-ai/
├── app/                        # FastAPI backend
│   ├── api/main.py             #   HTTP routes (/api/*), SSE streaming, auth, static UI
│   ├── agents/                 #   LangGraph workflow
│   │   ├── graph.py            #     graph wiring and routing
│   │   ├── nodes.py            #     supervisor, rag, analysis, technical, verification, general
│   │   └── state.py            #     shared agent state
│   ├── ingestion/              #   loaders (PDF/DOCX/TXT) and chunking
│   ├── rag/                    #   embeddings, ChromaDB store, hybrid retriever, reranker
│   ├── evaluation/             #   metrics and evaluation runner
│   ├── llm.py                  #   provider chain with failover, streaming
│   ├── services.py             #   application service (documents, chats, activity, settings)
│   └── config.py               #   settings from environment variables
├── web/                        # React + TypeScript + Tailwind frontend
│   ├── src/pages/              #   Dashboard, Documents, Assistant, Activity, Settings
│   ├── src/components/         #   UI components and design primitives
│   ├── src/lib/                #   API client, i18n (EN/FR), theme, queries
│   └── e2e/                    #   real-browser end-to-end tests
├── tests/                      # backend tests (pytest)
├── data/
│   ├── sample_docs/            #   demo documents (RA-200, NavBot, SM-40, JetArm datasheet)
│   └── evaluation/eval_set.json#   evaluation questions with gold labels
├── docs/                       # architecture, evaluation reports, screenshots
├── scripts/e2e.sh              # one-command browser end-to-end run
├── Dockerfile · docker-compose.yml
├── requirements.txt · requirements-dev.txt
└── .env.example                # configuration template (no secrets)
```

## API overview

Interactive docs are served at `/api/docs` when the app runs.

| Endpoint | Purpose |
|---|---|
| `GET /api/health` | Health check |
| `POST /api/documents` · `GET /api/documents` · `DELETE /api/documents/{id}` | Upload, list, delete documents |
| `POST /api/chat/stream` | Ask a question, streamed as Server-Sent Events |
| `GET /api/conversations` | Conversation history |
| `GET /api/activity` · `GET /api/stats` | Activity timeline and dashboard numbers |
| `GET/PUT /api/settings` | User preferences |

Maintenance endpoints: `/api/collections*`, `/api/graph`, `/api/evaluation/*`.

## Testing

```bash
pytest -q                          # 60 backend tests
cd web && npm run typecheck        # strict TypeScript
cd web && npm test                 # 14 frontend tests
cd web && npm run build            # production build
scripts/e2e.sh                     # headless-Chrome end-to-end run (29 checks)
python -m app.evaluation.run_eval  # retrieval and answer evaluation → docs/evaluation_report.md
```

## Deployment

- **Docker on any VPS** (Hetzner, OVH, Oracle Cloud Always Free…): `docker compose up -d --build`, then put a reverse proxy such as Caddy in front for HTTPS.
- **Platforms that run a Dockerfile** (Render, Railway, Fly.io): set the environment variables, and attach a **persistent disk at `/data`**, otherwise uploaded documents are lost on redeploy. Allow at least 1–2 GB of RAM when using the search models.
- Always set `ACCESS_CODE` on a public deployment and never expose the data volume.

## Project status and limitations

Honest list of what has and has not been verified:

| Area | Status |
|---|---|
| Upload → indexing → search → citations → history → settings → error handling | ✅ Backend tests and real-browser end-to-end tests (desktop, tablet, mobile, light/dark, EN/FR) |
| Streaming and provider failover | ✅ Verified against local stubs and simulated provider failures |
| Real Gemini / OpenRouter / Mistral / Groq responses | ⚠️ Request code follows the documented OpenAI-compatible protocol; answer quality with real models should be checked on your own documents |
| Sentence-Transformers embeddings and cross-encoder reranker | ⚠️ Implemented; automated tests and evaluation use the offline hashing embedder and lexical reranker |
| Evaluation | Small corpus (4 documents, 22 questions) tuned alongside the code, so results are optimistic. See [`docs/evaluation_report.md`](docs/evaluation_report.md) |
| Not included | OCR for scanned PDFs, per-user accounts, built-in rate limiting and TLS (use a reverse proxy) |

## Contributing and license

Issues and pull requests are welcome. Please run the test commands above before opening a PR.
Add a `LICENSE` file of your choice (MIT is a common default) before publishing.
