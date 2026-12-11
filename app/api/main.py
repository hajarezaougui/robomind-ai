"""FastAPI application. API lives under /api; the built React app (web/dist) is served from / when present.
Run: uvicorn app.api.main:app"""
import hmac
import json
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import APIRouter, Depends, FastAPI, File, Header, HTTPException, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from ..config import Settings
from ..ingestion.loaders import IngestionError
from ..llm import LLMError
from ..rag.store import NotFound, StoreError
from ..services import WORKSPACE, RoboMind

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("robomind.api")
VERSION = "2.0.0"
MAX_FILES_PER_UPLOAD = 10


class ChatRequest(BaseModel):
    question: str = Field(max_length=5000)
    collection: str = WORKSPACE
    conversation_id: str | None = None
    top_k: int | None = Field(default=None, ge=1, le=20)
    doc_ids: list[str] | None = Field(default=None, max_length=50)


class CollectionRequest(BaseModel):
    name: str


class EvalRequest(BaseModel):
    k: int = Field(default=5, ge=1, le=20)
    with_generation: bool = True


class PrefsRequest(BaseModel):
    answer_language: str | None = None
    detail: str | None = None
    max_sources: int | None = None


class LoginRequest(BaseModel):
    code: str


def create_app(settings: Settings | None = None, service: RoboMind | None = None) -> FastAPI:
    cfg = settings or (service.s if service else Settings())

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.rm = service or RoboMind(cfg)
        yield

    app = FastAPI(title="RoboMind AI", version=VERSION, lifespan=lifespan, docs_url="/api/docs", openapi_url="/api/openapi.json", redoc_url=None)
    origins = [o.strip() for o in cfg.cors_origins.split(",") if o.strip()]
    app.add_middleware(CORSMiddleware, allow_origins=origins, allow_methods=["*"], allow_headers=["*"])

    @app.middleware("http")
    async def guard_upload_size(request: Request, call_next):
        """Refuse absurd upload bodies before the multipart parser sees them."""
        limit = (cfg.max_upload_mb * MAX_FILES_PER_UPLOAD + 1) * 1024 * 1024
        if request.method == "POST" and request.url.path.endswith("/documents") and int(request.headers.get("content-length") or 0) > limit:
            return JSONResponse({"detail": f"That upload is too large. Files can be up to {cfg.max_upload_mb} MB each."}, status_code=413)
        return await call_next(request)

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        resp = await call_next(request)
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        resp.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        resp.headers.setdefault("Referrer-Policy", "same-origin")
        return resp

    # ---- errors: always a short, human message; details only go to the server log ------------
    def err(status: int, msg: str) -> JSONResponse:
        return JSONResponse({"detail": msg}, status_code=status)

    @app.exception_handler(NotFound)
    async def _nf(_: Request, e: NotFound): return err(404, str(e))

    @app.exception_handler(StoreError)
    async def _se(_: Request, e: StoreError): return err(409 if "already" in str(e) or "still being" in str(e) else 422, str(e))

    @app.exception_handler(IngestionError)
    async def _ie(_: Request, e: IngestionError): return err(422, str(e))

    @app.exception_handler(LLMError)
    async def _le(_: Request, e: LLMError):
        log.warning("LLM error: %s", e)
        return err(502, "The AI service is temporarily unavailable. Please try again in a moment.")

    @app.exception_handler(ValueError)
    async def _ve(_: Request, e: ValueError): return err(422, str(e))

    @app.exception_handler(RequestValidationError)
    async def _rv(_: Request, e: RequestValidationError): return err(422, "Some of the information sent isn't valid. Please check it and try again.")

    @app.exception_handler(HTTPException)
    async def _he(_: Request, e: HTTPException): return err(e.status_code, str(e.detail))

    @app.exception_handler(Exception)
    async def _any(request: Request, e: Exception):
        log.exception("Unhandled error on %s %s", request.method, request.url.path)
        return err(500, "Something went wrong on our side. Please try again.")

    # ---- access control (optional) ------------------------------------------------------------
    def guard(x_access_code: str | None = Header(default=None)):
        if cfg.access_code and not hmac.compare_digest((x_access_code or "").encode(), cfg.access_code.encode()):
            raise HTTPException(401, "Please enter your access code.")

    rm = lambda r: r.app.state.rm  # noqa: E731
    public, api = APIRouter(prefix="/api"), APIRouter(prefix="/api", dependencies=[Depends(guard)])

    @public.get("/health")
    def health(): return {"status": "ok", "version": VERSION}

    @public.get("/auth/status")
    def auth_status(): return {"required": bool(cfg.access_code)}

    @public.post("/auth/login")
    def login(body: LoginRequest):
        if cfg.access_code and not hmac.compare_digest(body.code.encode(), cfg.access_code.encode()):
            raise HTTPException(401, "That access code isn't correct.")
        return {"ok": True}

    # ---- web app endpoints ------------------------------------------------------------------
    @api.get("/stats")
    def stats(r: Request): return rm(r).stats()

    @api.get("/documents")
    def documents(r: Request): return rm(r).list_library()

    @api.post("/documents", status_code=202)
    async def upload(r: Request, files: list[UploadFile] = File(...)):
        if len(files) > MAX_FILES_PER_UPLOAD:
            raise HTTPException(422, f"Please upload at most {MAX_FILES_PER_UPLOAD} files at a time.")
        out = []
        for f in files:
            try:
                out.append({"filename": f.filename, "accepted": True, "document": rm(r).submit_upload(f.filename or "", await f.read(cfg.max_upload_mb * 1024 * 1024 + 1))})
            except (IngestionError, StoreError) as e:
                out.append({"filename": f.filename, "accepted": False, "error": str(e)})
        return out

    @api.delete("/documents/{doc_id}")
    def delete_document(doc_id: str, r: Request):
        rm(r).remove_document(doc_id)
        return {"deleted": doc_id}

    @api.delete("/documents")
    def delete_all_documents(r: Request): return {"deleted": rm(r).remove_all_documents()}

    @api.get("/documents/{doc_id}/file")
    def document_file(doc_id: str, r: Request):
        path, name, media = rm(r).document_file(doc_id)
        return FileResponse(path, media_type=media, filename=name, content_disposition_type="inline")

    @api.post("/chat")
    def chat(body: ChatRequest, r: Request):
        res = rm(r).ask(body.question, body.collection, body.conversation_id, body.top_k, doc_ids=body.doc_ids)
        return {k: v for k, v in res.items() if k not in ("claims", "logs", "best_relevance")}

    @api.post("/chat/stream")
    def chat_stream(body: ChatRequest, r: Request):
        events = rm(r).ask_stream(body.question, body.collection, body.conversation_id, body.doc_ids)  # validates eagerly

        def sse():
            for ev in events:
                if ev["type"] == "final":
                    ev = {"type": "final", "result": {k: v for k, v in ev["result"].items() if k not in ("claims", "logs", "best_relevance")}}
                yield f"data: {json.dumps(ev, ensure_ascii=False)}\n\n"

        return StreamingResponse(sse(), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})

    @api.get("/conversations")
    def conversations(r: Request): return rm(r).list_conversations()

    @api.get("/conversations/{cid}")
    def conversation(cid: str, r: Request): return rm(r).get_conversation(cid)

    @api.delete("/conversations/{cid}")
    def delete_conversation(cid: str, r: Request):
        rm(r).delete_conversation(cid)
        return {"deleted": cid}

    @api.delete("/conversations")
    def delete_conversations(r: Request): return {"deleted": rm(r).clear_conversations()}

    @api.get("/activity")
    def activity(r: Request, limit: int = 50, type: str | None = None): return rm(r).list_activity(min(max(limit, 1), 200), type)

    @api.get("/settings")
    def get_settings(r: Request): return {**rm(r).get_prefs(), "ai_connected": rm(r).llm.available, "version": VERSION}

    @api.put("/settings")
    def put_settings(body: PrefsRequest, r: Request):
        return {**rm(r).set_prefs(body.model_dump(exclude_none=True)), "ai_connected": rm(r).llm.available, "version": VERSION}

    # ---- developer / maintenance endpoints (not used by the web app) -------------------------
    @api.get("/collections")
    def collections(r: Request): return rm(r).store.list_collections()

    @api.post("/collections", status_code=201)
    def create_collection(body: CollectionRequest, r: Request):
        rm(r).store.create_collection(body.name)
        return {"name": body.name}

    @api.delete("/collections/{name}")
    def delete_collection(name: str, r: Request):
        rm(r).store.delete_collection(name)
        return {"deleted": name}

    @api.get("/collections/{name}/documents")
    def collection_documents(name: str, r: Request): return rm(r).store.list_documents(name)

    @api.post("/collections/{name}/documents", status_code=201)
    async def collection_upload(name: str, r: Request, files: list[UploadFile] = File(...)):
        results = []
        for f in files:
            try:
                results.append({"filename": f.filename, "status": "indexed", **rm(r).ingest(name, f.filename or "", await f.read())})
            except NotFound:
                raise
            except (IngestionError, StoreError) as e:
                results.append({"filename": f.filename, "status": "rejected", "error": str(e)})
        if results and all(x["status"] == "rejected" for x in results):
            raise HTTPException(422, detail="; ".join(f"{x['filename']}: {x['error']}" for x in results))
        return results

    @api.delete("/collections/{name}/documents/{doc_id}")
    def collection_delete_document(name: str, doc_id: str, r: Request): return {"deleted_chunks": rm(r).delete_document(name, doc_id)}

    @api.get("/graph")
    def graph(r: Request): return rm(r).graph_structure()

    @api.post("/evaluation/run")
    def run_eval(body: EvalRequest, r: Request):
        from ..evaluation.runner import run_evaluation
        return run_evaluation(rm(r), k=body.k, with_generation=body.with_generation)

    @api.get("/evaluation/latest")
    def latest_eval(r: Request):
        from ..evaluation.runner import load_latest
        res = load_latest(rm(r))
        if not res:
            raise NotFound("No evaluation has been run yet.")
        return res

    app.include_router(public)
    app.include_router(api)

    # ---- single-page app ----------------------------------------------------------------------
    dist = cfg.frontend_dist.resolve()
    if (dist / "index.html").exists():
        if (dist / "assets").is_dir():
            app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")

        @app.get("/{path:path}", include_in_schema=False)
        def spa(path: str):
            if path.startswith("api/"):
                raise HTTPException(404, "Not found.")
            target = (dist / path).resolve()
            if path and target.is_file() and dist in target.parents:
                return FileResponse(target)
            return FileResponse(dist / "index.html", headers={"Cache-Control": "no-cache"})

    return app


app = create_app()
