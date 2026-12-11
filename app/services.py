"""Application service layer: ingestion, document management, conversations, and the ask() entry point."""
import hashlib
import json
import logging
import mimetypes
import re
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

from .agents.graph import build_graph, graph_structure
from .agents.nodes import Agents
from .config import Settings
from .ingestion.chunking import chunk_pages
from .ingestion.loaders import SUPPORTED_EXTENSIONS, IngestionError, load_document
from .llm import LLM
from .rag.embeddings import get_embedder
from .rag.reranker import get_reranker
from .rag.retriever import Retriever
from .rag.store import NotFound, StoreError, VectorStore

log = logging.getLogger(__name__)
WORKSPACE = "default"  # the web app uses a single document library
MAX_QUESTION_CHARS = 2000
DEFAULT_PREFS = {"answer_language": "auto", "detail": "balanced", "max_sources": 5}
PREF_CHOICES = {"answer_language": {"auto", "en", "fr"}, "detail": {"concise", "balanced", "detailed"}, "max_sources": {3, 5, 8}}
GENERIC_PROCESSING_ERROR = "We couldn't process this file. Please check that it isn't damaged and try again."
ID_RE = re.compile(r"^[a-f0-9]{8,32}$")


class RoboMind:
    def __init__(self, settings: Settings | None = None, embedder=None, reranker=None, llm: LLM | None = None):
        self.s = settings or Settings()
        self.s.data_dir.mkdir(parents=True, exist_ok=True)
        self.embedder = embedder or get_embedder(self.s)
        self.reranker = reranker or get_reranker(self.s)
        self.llm = llm or LLM(self.s)
        self.store = VectorStore(self.s, self.embedder.name)
        self.retriever = Retriever(self.store, self.embedder, self.reranker, self.s)
        self.agents = Agents(self.s, self.llm, self.retriever)
        self.graph = build_graph(self.agents)
        self.conv_dir = self.s.data_dir / "conversations"
        self.upload_dir = self.s.data_dir / "uploads"
        self.conv_dir.mkdir(exist_ok=True)
        self.upload_dir.mkdir(exist_ok=True)
        self._lock = threading.RLock()
        self._pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="indexer")  # one file at a time
        self._registry_path = self.s.data_dir / "documents.json"
        self._events_path = self.s.data_dir / "activity.jsonl"
        self._prefs_path = self.s.data_dir / "preferences.json"
        self.store.create_collection(WORKSPACE)
        self._fail_interrupted()

    # ------------------------------------------------------------------ status
    def status(self) -> dict:
        cols = self.store.list_collections()
        return {"embedder": self.embedder.name, "reranker": self.reranker.name, "llm": self.llm.label,
                "llm_available": self.llm.available, "collections": len(cols),
                "documents": sum(c["documents"] for c in cols), "chunks": sum(c["chunks"] for c in cols),
                "conversations": len(list(self.conv_dir.glob("*.json")))}

    # --------------------------------------------------------------- documents
    def ingest(self, collection: str, filename: str, data: bytes) -> dict:
        name = re.sub(r"[^\w.\- ()]", "_", Path(filename).name)[:120] or "document"
        ext = Path(name).suffix.lower()
        if ext not in SUPPORTED_EXTENSIONS:
            raise IngestionError(f"Unsupported file type '{ext}'. Allowed: .pdf, .txt, .docx.")
        if not data:
            raise IngestionError("The file is empty.")
        if len(data) > self.s.max_upload_mb * 1024 * 1024:
            raise IngestionError(f"File exceeds the {self.s.max_upload_mb} MB limit.")
        self.store._col(collection)  # raises NotFound
        doc_id = hashlib.sha1(data).hexdigest()[:12]
        if any(d["doc_id"] == doc_id for d in self.store.list_documents(collection)):
            raise StoreError(f"'{name}' is already indexed in '{collection}'.")
        path = self.upload_dir / collection / f"{doc_id}_{name}"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        try:
            chunks = chunk_pages(load_document(path), self.s.chunk_size, self.s.chunk_overlap)
            if not chunks:
                raise IngestionError("Document produced no usable text chunks.")
            embs = []
            for i in range(0, len(chunks), 64):
                embs += self.embedder.embed([c.text for c in chunks[i:i + 64]])
            self.store.add_document(collection, doc_id, name, chunks, embs,
                                    {"uploaded_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                                     "size_kb": round(len(data) / 1024, 1)})
        except Exception:
            path.unlink(missing_ok=True)
            raise
        return {"doc_id": doc_id, "name": name, "chunks": len(chunks)}

    def delete_document(self, collection: str, doc_id: str) -> int:
        n = self.store.delete_document(collection, doc_id)
        for f in (self.upload_dir / collection).glob(f"{doc_id}_*"):
            f.unlink(missing_ok=True)
        return n

    # ------------------------------------------------------------ conversations
    def _conv_path(self, cid: str) -> Path:
        if not ID_RE.match(cid):
            raise NotFound("Invalid conversation id.")
        return self.conv_dir / f"{cid}.json"

    def get_conversation(self, cid: str) -> dict:
        p = self._conv_path(cid)
        if not p.exists():
            raise NotFound("Conversation not found.")
        return json.loads(p.read_text())

    def list_conversations(self) -> list[dict]:
        out = []
        for p in self.conv_dir.glob("*.json"):
            c = json.loads(p.read_text())
            out.append({"id": c["id"], "title": c["title"], "collection": c["collection"], "updated": c["updated"],
                        "messages": len(c["messages"])})
        return sorted(out, key=lambda c: c["updated"], reverse=True)

    def delete_conversation(self, cid: str):
        p = self._conv_path(cid)
        if not p.exists():
            raise NotFound("Conversation not found.")
        p.unlink()

    # ------------------------------------------------------------- preferences
    def get_prefs(self) -> dict:
        try:
            saved = json.loads(self._prefs_path.read_text())
        except (OSError, ValueError):
            saved = {}
        return {**DEFAULT_PREFS, **{k: v for k, v in saved.items() if k in DEFAULT_PREFS and v in PREF_CHOICES[k]}}

    def set_prefs(self, changes: dict) -> dict:
        for k, v in changes.items():
            if k not in PREF_CHOICES or v not in PREF_CHOICES[k]:
                raise ValueError("That setting value isn't supported.")
        prefs = {**self.get_prefs(), **changes}
        with self._lock:
            self._prefs_path.write_text(json.dumps(prefs))
        return prefs

    # --------------------------------------------------------- activity events
    def log_event(self, kind: str, title: str, **data):
        rec = {"id": uuid.uuid4().hex[:12], "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"), "type": kind, "title": title, **data}
        with self._lock:
            with self._events_path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    def list_activity(self, limit: int = 50, kind: str | None = None) -> list[dict]:
        try:
            lines = self._events_path.read_text(encoding="utf-8").splitlines()
        except OSError:
            return []
        out = []
        for line in reversed(lines):
            try:
                e = json.loads(line)
            except ValueError:
                continue
            if kind and e["type"] != kind and not (kind == "document" and e["type"].startswith("document")):
                continue
            out.append(e)
            if len(out) >= limit:
                break
        return out

    # ------------------------------------------------- document library (web app)
    def _load_registry(self) -> dict:
        try:
            return json.loads(self._registry_path.read_text())
        except (OSError, ValueError):
            return {}

    def _update_record(self, doc_id: str, **changes) -> dict | None:
        with self._lock:
            reg = self._load_registry()
            if doc_id not in reg:
                return None
            reg[doc_id].update(changes)
            self._registry_path.write_text(json.dumps(reg))
            return reg[doc_id]

    def _fail_interrupted(self):
        """Files left 'processing' by a crash/restart can never finish; mark them failed so the user can re-upload."""
        with self._lock:
            reg = self._load_registry()
            changed = False
            for rec in reg.values():
                if rec["status"] == "processing":
                    rec.update(status="failed", error="Processing was interrupted. Please upload the file again.")
                    changed = True
            if changed:
                self._registry_path.write_text(json.dumps(reg))

    def list_library(self) -> list[dict]:
        with self._lock:
            reg = self._load_registry()
        out = list(reg.values())
        for d in self.store.list_documents(WORKSPACE):  # documents indexed before the registry existed
            if d["doc_id"] not in reg:
                out.append({"id": d["doc_id"], "name": d["name"], "ext": Path(d["name"]).suffix.lower().lstrip("."), "size_kb": d["size_kb"],
                            "status": "ready", "error": None, "uploaded_at": d["uploaded_at"], "pages": d["pages"], "chunks": d["chunks"]})
        return sorted(out, key=lambda r: r["uploaded_at"], reverse=True)

    def library_doc(self, doc_id: str) -> dict:
        rec = next((d for d in self.list_library() if d["id"] == doc_id), None)
        if not rec:
            raise NotFound("That document no longer exists.")
        return rec

    def submit_upload(self, filename: str, data: bytes) -> dict:
        """Validates and stores the file, then indexes it in the background. Returns the library record (status 'processing')."""
        name = re.sub(r"[^\w.\- ()]", "_", Path(filename or "").name)[:120] or "document"
        ext = Path(name).suffix.lower()
        if ext not in SUPPORTED_EXTENSIONS:
            raise IngestionError("Only PDF, DOCX and TXT files are supported.")
        if not data:
            raise IngestionError("This file is empty.")
        if len(data) > self.s.max_upload_mb * 1024 * 1024:
            raise IngestionError(f"This file is larger than the {self.s.max_upload_mb} MB limit.")
        doc_id = hashlib.sha1(data).hexdigest()[:12]
        with self._lock:
            existing = next((d for d in self.list_library() if d["id"] == doc_id), None)
            if existing and existing["status"] != "failed":
                raise StoreError(f"\u201c{existing['name']}\u201d is already in your library.")
            path = self.upload_dir / WORKSPACE / f"{doc_id}_{name}"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
            rec = {"id": doc_id, "name": name, "ext": ext.lstrip("."), "size_kb": round(len(data) / 1024, 1), "status": "processing",
                   "error": None, "uploaded_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "pages": 0, "chunks": 0}
            reg = self._load_registry()
            reg[doc_id] = rec
            self._registry_path.write_text(json.dumps(reg))
        self._pool.submit(self._process, doc_id, path)
        return rec

    def _process(self, doc_id: str, path: Path):
        rec = self._load_registry().get(doc_id)
        if not rec:
            return
        try:
            pages = load_document(path)
            chunks = chunk_pages(pages, self.s.chunk_size, self.s.chunk_overlap)
            if not chunks:
                raise IngestionError("No readable text found in this document.")
            embs = []
            for i in range(0, len(chunks), 64):
                embs += self.embedder.embed([c.text for c in chunks[i:i + 64]])
            self.store.add_document(WORKSPACE, doc_id, rec["name"], chunks, embs,
                                    {"uploaded_at": rec["uploaded_at"], "size_kb": rec["size_kb"]})
            self._update_record(doc_id, status="ready", chunks=len(chunks), pages=len([p for p in pages if p.page]))
            self.log_event("document_added", rec["name"], document_id=doc_id)
        except IngestionError as e:
            self._fail_upload(doc_id, rec, path, str(e))
        except Exception:  # never leak internals to the user; the full trace goes to the server log
            log.exception("Indexing failed for %s", rec["name"])
            self._fail_upload(doc_id, rec, path, GENERIC_PROCESSING_ERROR)

    def _fail_upload(self, doc_id, rec, path, message):
        path.unlink(missing_ok=True)
        self._update_record(doc_id, status="failed", error=message)
        self.log_event("document_failed", rec["name"], document_id=doc_id, error=message)

    def remove_document(self, doc_id: str) -> None:
        rec = self.library_doc(doc_id)
        if rec["status"] == "processing":
            raise StoreError("This document is still being processed. Try again in a moment.")
        try:
            self.store.delete_document(WORKSPACE, doc_id)
        except NotFound:
            pass  # failed uploads were never indexed
        for f in (self.upload_dir / WORKSPACE).glob(f"{doc_id}_*"):
            f.unlink(missing_ok=True)
        with self._lock:
            reg = self._load_registry()
            reg.pop(doc_id, None)
            self._registry_path.write_text(json.dumps(reg))
        self.log_event("document_removed", rec["name"])

    def remove_all_documents(self) -> int:
        n = 0
        for d in self.list_library():
            if d["status"] != "processing":
                self.remove_document(d["id"])
                n += 1
        return n

    def document_file(self, doc_id: str) -> tuple[Path, str, str]:
        rec = self.library_doc(doc_id)
        path = next((self.upload_dir / WORKSPACE).glob(f"{doc_id}_*"), None)
        if not path:
            raise NotFound("The original file is not available.")
        return path, rec["name"], mimetypes.guess_type(rec["name"])[0] or "application/octet-stream"

    def stats(self) -> dict:
        lib = self.list_library()
        questions = convs = 0
        for p in self.conv_dir.glob("*.json"):
            try:
                c = json.loads(p.read_text())
            except ValueError:
                continue
            convs += 1
            questions += sum(m["role"] == "user" for m in c["messages"])
        count = lambda st: sum(d["status"] == st for d in lib)  # noqa: E731
        return {"documents": {"ready": count("ready"), "processing": count("processing"), "failed": count("failed")},
                "library_kb": round(sum(d["size_kb"] for d in lib if d["status"] == "ready"), 1),
                "questions": questions, "conversations": convs, "ai_connected": self.llm.available}

    def clear_conversations(self) -> int:
        files = list(self.conv_dir.glob("*.json"))
        for f in files:
            f.unlink(missing_ok=True)
        return len(files)

    # ---------------------------------------------------------------------- ask
    def _prepare(self, question, collection, conversation_id, top_k, doc_ids):
        question = (question or "").strip()
        if not question:
            raise ValueError("Please type a question.")
        if len(question) > MAX_QUESTION_CHARS:
            raise ValueError(f"Your question is too long (maximum {MAX_QUESTION_CHARS} characters).")
        self.store._col(collection)  # NotFound if missing
        if doc_ids:
            known = {d["id"] for d in self.list_library() if d["status"] == "ready"} if collection == WORKSPACE else \
                {d["doc_id"] for d in self.store.list_documents(collection)}
            if not set(doc_ids) <= known:
                raise NotFound("One of the selected documents is no longer available.")
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        conv = self.get_conversation(conversation_id) if conversation_id else {
            "id": uuid.uuid4().hex[:16], "title": question[:60], "collection": collection, "created": now, "messages": []}
        msgs = conv["messages"][-6:]
        history = []
        for i, m in enumerate(msgs):  # "ok" = this user question was actually answered (not abstained / small talk)
            reply = msgs[i + 1] if m["role"] == "user" and i + 1 < len(msgs) else None
            path = ((reply or {}).get("meta") or {}).get("path", ["", "verification"])
            history.append({"role": m["role"], "content": m["content"], "ok": path[-1] not in ("insufficient", "smalltalk")})
        prefs = self.get_prefs()
        empty = not doc_ids and self.store._col(collection).count() == 0
        inputs = {"no_documents": empty, "question": question, "history": history, "collection": collection, "top_k": top_k or prefs["max_sources"],
                  "language_pref": prefs["answer_language"], "detail": prefs["detail"], "logs": [],
                  **({"doc_ids": list(doc_ids)} if doc_ids else {})}
        return {"question": question, "conv": conv, "now": now, "inputs": inputs, "collection": collection}

    @staticmethod
    def _steps(logs: list[dict], st: dict) -> list[dict]:
        """User-facing timeline of what the assistant did. The UI localises each `key`; no internals are exposed."""
        srcs, claims, out, writes = st.get("sources", []), st.get("claims", []), [], 0
        for l in logs:
            a, step = l["agent"], {"ms": round(l.get("ms", 0))}
            if a == "supervisor":
                step["key"] = "understand"
            elif a == "rag":
                step.update(key="search", passages=len(srcs), documents=len({x["doc_id"] for x in srcs}), found=bool(st.get("sufficient")))
            elif a == "analysis":
                step["key"] = "analyze"
            elif a == "technical":
                writes += 1
                step.update(key="write", revised=writes > 1)
            elif a == "verification":
                step.update(key="verify", checked=len(claims), confirmed=sum(c["supported"] for c in claims))
            elif a == "general":
                step["key"] = "write"
            elif a == "insufficient":
                step["key"] = "not_found"
            else:
                step["key"] = "reply"
            out.append(step)
        return out

    def _finalize(self, ctx: dict, st: dict, latency: int, persist: bool) -> dict:
        answer, conv = st["answer"], ctx["conv"]
        cited = {int(n) for n in re.findall(r"\[(\d+)\]", answer)}
        sources = [{"number": i, "doc_id": x["doc_id"], "doc_name": x["doc_name"], "page": x["page"], "section": x["section"],
                    "text": x["text"], "cited": i in cited,
                    "match": "strong" if x["relevance"] >= 0.6 else "good" if x["relevance"] >= 0.4 else "weak"}
                   for i, x in enumerate(st.get("sources", []), 1)]
        result = {
            "conversation_id": conv["id"], "answer": answer, "confidence": st.get("confidence", 0.0),
            "confidence_label": st.get("confidence_label", "n/a"), "language": st["language"], "intent": st["intent"],
            "generation_mode": st.get("generation_mode", "none"), "sources": sources,
            "steps": self._steps(st["logs"], st), "path": [l["agent"] for l in st["logs"]], "latency_ms": latency,
            "unverified": sum(not c["supported"] for c in st.get("claims", [])),
            # internal diagnostics (used by the evaluation module only)
            "claims": st.get("claims", []), "logs": st["logs"], "best_relevance": st.get("best_relevance", 0.0),
        }
        if persist:
            public = {k: v for k, v in result.items() if k not in ("claims", "logs", "best_relevance")}
            conv["messages"] += [{"role": "user", "content": ctx["question"], "ts": ctx["now"]},
                                 {"role": "assistant", "content": answer, "ts": ctx["now"], "meta": public}]
            conv["updated"] = ctx["now"]
            conv["collection"] = ctx["collection"]
            self._conv_path(conv["id"]).write_text(json.dumps(conv, ensure_ascii=False))
            if ctx["collection"] == WORKSPACE:
                self.log_event("question", ctx["question"][:140], conversation_id=conv["id"], steps=result["steps"],
                               confidence_label=result["confidence_label"], latency_ms=latency,
                               documents=list(dict.fromkeys(s["doc_name"] for s in sources if s["cited"])))
        return result

    def ask(self, question: str, collection: str, conversation_id: str | None = None, top_k: int | None = None,
            persist: bool = True, doc_ids: list[str] | None = None) -> dict:
        ctx = self._prepare(question, collection, conversation_id, top_k, doc_ids)
        t0 = time.perf_counter()
        st = self.graph.invoke(ctx["inputs"])
        return self._finalize(ctx, st, round((time.perf_counter() - t0) * 1000), persist)

    def ask_stream(self, question: str, collection: str, conversation_id: str | None = None, doc_ids: list[str] | None = None):
        """Validates eagerly (so HTTP errors are real status codes), then returns a generator of events:
        step (start/done), token, reset, final, error."""
        ctx = self._prepare(question, collection, conversation_id, None, doc_ids)
        ctx["inputs"]["stream"] = True
        return self._stream(ctx)

    def _stream(self, ctx: dict):
        t0, last = time.perf_counter(), None
        yield {"type": "start", "conversation_id": ctx["conv"]["id"]}
        try:
            for mode, chunk in self.graph.stream(ctx["inputs"], stream_mode=["tasks", "values", "custom"]):
                if mode == "tasks":
                    yield {"type": "step", "name": chunk["name"], "state": "start" if "input" in chunk else "done"}
                elif mode == "custom":
                    yield chunk
                else:
                    last = chunk
            yield {"type": "final", "result": self._finalize(ctx, last, round((time.perf_counter() - t0) * 1000), True)}
        except Exception:
            log.exception("Streaming answer failed")
            yield {"type": "error", "message": "Something went wrong while preparing the answer. Please try again."}

    def graph_structure(self) -> dict:
        return graph_structure(self.graph)
