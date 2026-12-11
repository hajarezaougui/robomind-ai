# Architecture

```mermaid
flowchart LR
    subgraph UI[React + TypeScript app]
      D[Dashboard] --- DOC[My Documents] --- CH[AI Assistant] --- AC[Activity] --- ST[Settings]
    end
    UI -->|HTTP + SSE /api| API[FastAPI]
    API --> SVC[RoboMind service]
    SVC --> ING[Ingestion<br/>PDF/TXT/DOCX → clean → chunk]
    ING --> EMB[Embedder<br/>Sentence Transformers | hashing fallback]
    EMB --> CHROMA[(ChromaDB<br/>1 collection per corpus)]
    SVC --> GRAPH{{LangGraph}}
    GRAPH --> RET[Hybrid retriever<br/>dense + BM25 → RRF → rerank]
    RET --> CHROMA
    GRAPH --> LLM[LLM client<br/>Anthropic | OpenAI-compatible | offline]
    SVC --> CONV[(Conversations JSON)]
```

## Agent graph

```mermaid
flowchart TD
    S[Supervisor<br/>language, intent, query rewrite, route] -->|greeting| SM[Smalltalk]
    S --> R[RAG agent<br/>hybrid retrieval + rerank]
    R -->|evidence too weak| I[Insufficient-information reply]
    R -->|lookup| T[Technical agent]
    R -->|troubleshooting / comparison| A[Analysis agent] --> T
    T --> V[Verification agent<br/>claim-level support, numbers, scope]
    V -->|unsupported claims, LLM mode, once| T
    V --> E((End))
    SM --> E
    I --> E
```

| Agent | Responsibility | LLM path | Offline fallback |
|---|---|---|---|
| Supervisor | language detection, follow-up rewrite, EN/FR query expansion, routing | JSON plan | regex/heuristics |
| RAG | retrieve, score, decide whether evidence suffices, find identifiers absent from sources | – | – |
| Analysis | extract facts/gaps (only for analytical questions) | notes | best sentences |
| Technical | write cited answer | grounded generation | greedy concept-coverage extraction |
| Verification | per-claim support, numeric check, document-scope check, confidence | + LLM judge | rule-based only |

## Retrieval
1. Dense search (Chroma, cosine) and BM25 each return `CANDIDATE_K` hits.
2. Reciprocal Rank Fusion (k=60) merges them.
3. A reranker re-scores the candidates: multilingual cross-encoder if available, else IDF-weighted concept/bigram overlap.
4. The best rerank score is the relevance shown in the UI; below `MIN_RELEVANCE` the system abstains.

## Verification checks (rule-based)
- Claim support = IDF-weighted share of claim terms found in a 1–2 sentence window of a cited passage.
- Every number in a claim must appear in the cited passages (catches invented torques/voltages).
- Identifier terms in the question (`M10`, `E402`) that appear in no retrieved passage are reported.
- Identifier terms that occur in only one document (`N5`) scope the question: claims cited from other documents are rejected.

## Web app notes
- **Uploads are asynchronous.** `POST /api/documents` stores the file and returns immediately (`processing`); a single background worker extracts, chunks, embeds and indexes it, updating a registry (`ready` / `failed` + a friendly reason). The UI polls while anything is processing.
- **Streaming.** `POST /api/chat/stream` returns server-sent events: `step` (agent start/done), `token` (LLM deltas from the Technical agent), `reset` (draft discarded after a verifier-requested rewrite), `final` (verified answer, sources, plain-language steps), `error`. Only the final, verified answer is saved.
- **No internals leave the server.** Responses contain friendly labels, sources and steps; relevance scores, claim tables and agent logs stay server-side (used by the evaluation module only). Unhandled errors return a generic message and are logged with the trace.
- **Access control.** Optional single shared `ACCESS_CODE` (header `X-Access-Code`, constant-time compare). There are no per-user accounts: the app is a single shared workspace.
