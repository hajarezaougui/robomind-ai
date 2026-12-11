import json
import threading
import time
from http.server import HTTPServer

import pytest
from conftest import SAMPLES
from fastapi.testclient import TestClient

from app.api.main import create_app
from app.config import Settings


def make_client(tmp_path, **kw):
    kw.setdefault("frontend_dist", tmp_path / "no-ui")  # never depend on a build present on disk
    s = Settings(data_dir=tmp_path, embedding_backend="hashing", reranker_backend="lexical", **kw)
    return TestClient(create_app(s), raise_server_exceptions=False)


@pytest.fixture()
def client(tmp_path):
    with make_client(tmp_path) as c:
        yield c


def upload(c, name, data=None, headers=None):
    data = data if data is not None else (SAMPLES / name).read_bytes()
    return c.post("/api/documents", files=[("files", (name, data))], headers=headers or {})


def wait_ready(c, doc_id, timeout=20, headers=None):
    end = time.time() + timeout
    while time.time() < end:
        d = next(d for d in c.get("/api/documents", headers=headers or {}).json() if d["id"] == doc_id)
        if d["status"] != "processing":
            return d
        time.sleep(0.1)
    raise AssertionError("still processing")


def load_samples(c):
    ids = {}
    for f in ("RA200_maintenance_manual.txt", "NavBot_N5_troubleshooting.docx", "SM40_guide_servo_fr.pdf"):
        r = upload(c, f).json()[0]
        assert r["accepted"] and r["document"]["status"] == "processing"
        ids[f] = r["document"]["id"]
    for i in ids.values():
        assert wait_ready(c, i)["status"] == "ready"
    return ids


def sse(resp):
    return [json.loads(l[6:]) for l in resp.text.split("\n\n") if l.startswith("data: ")]


def test_upload_lifecycle_and_stats(client):
    ids = load_samples(client)
    docs = client.get("/api/documents").json()
    assert {d["name"] for d in docs} == set(ids) and all(d["status"] == "ready" and d["chunks"] > 0 for d in docs)
    pdf = next(d for d in docs if d["ext"] == "pdf")
    assert pdf["pages"] == 3
    st = client.get("/api/stats").json()
    assert st["documents"]["ready"] == 3 and st["questions"] == 0
    assert client.get(f"/api/documents/{pdf['id']}/file").headers["content-type"] == "application/pdf"
    assert client.delete(f"/api/documents/{pdf['id']}").status_code == 200
    assert len(client.get("/api/documents").json()) == 2
    assert client.delete(f"/api/documents/{pdf['id']}").status_code == 404
    kinds = [e["type"] for e in client.get("/api/activity").json()]
    assert "document_added" in kinds and "document_removed" in kinds


def test_rejections_and_failures_are_friendly(client):
    bad_ext = upload(client, "virus.exe", b"MZ").json()[0]
    assert not bad_ext["accepted"] and "PDF, DOCX and TXT" in bad_ext["error"]
    assert not upload(client, "empty.txt", b"").json()[0]["accepted"]
    first = upload(client, "a.txt", b"Hello robot arm payload is 8 kg and so on and so on.").json()[0]
    assert first["accepted"]
    wait_ready(client, first["document"]["id"])
    dup = upload(client, "a2.txt", b"Hello robot arm payload is 8 kg and so on and so on.").json()[0]
    assert not dup["accepted"] and "already in your library" in dup["error"]
    broken = upload(client, "broken.pdf", b"%PDF-1.4 garbage").json()[0]
    d = wait_ready(client, broken["document"]["id"])
    assert d["status"] == "failed"
    assert "PDF" in d["error"] and "Traceback" not in d["error"] and "pypdf" not in d["error"].lower()
    assert client.delete(f"/api/documents/{d['id']}").status_code == 200  # failed uploads can be removed


def test_chat_stream_and_scoping_and_history(client):
    ids = load_samples(client)
    r = client.post("/api/chat/stream", json={"question": "What is the torque for M8 base bolts?"})
    assert r.headers["content-type"].startswith("text/event-stream")
    evs = sse(r)
    assert evs[0]["type"] == "start" and evs[-1]["type"] == "final"
    assert [e["name"] for e in evs if e["type"] == "step" and e["state"] == "start"][:2] == ["supervisor", "rag"]
    res = evs[-1]["result"]
    assert "24" in res["answer"] and res["sources"][0]["doc_id"] == ids["RA200_maintenance_manual.txt"]
    assert {"claims", "logs", "best_relevance"}.isdisjoint(res)  # no internals reach the browser
    assert [s["key"] for s in res["steps"]] == ["understand", "search", "write", "verify"]
    assert all(s["match"] in ("strong", "good", "weak") for s in res["sources"])
    # scoping: asking only the French PDF about an English-doc fact must not return the RA-200 text
    scoped = client.post("/api/chat", json={"question": "What is the torque for M8 base bolts?", "doc_ids": [ids["SM40_guide_servo_fr.pdf"]]}).json()
    assert all(s["doc_name"].startswith("SM40") for s in scoped["sources"])
    assert "24 N" not in scoped["answer"]
    assert client.post("/api/chat", json={"question": "hi?", "doc_ids": ["deadbeef0000"]}).status_code == 404
    # history + stats + activity
    cid = res["conversation_id"] if "conversation_id" in res else evs[0]["conversation_id"]
    conv = client.get(f"/api/conversations/{cid}").json()
    assert len(conv["messages"]) == 2 and conv["messages"][1]["meta"]["steps"]
    assert client.get("/api/stats").json()["questions"] == 2
    q = client.get("/api/activity?type=question").json()      # newest first
    assert len(q) == 2 and all(e["steps"] for e in q) and q[-1]["documents"] == ["RA200_maintenance_manual.txt"]
    assert client.delete("/api/conversations").json()["deleted"] == 2


def test_settings_validation_and_effect(client):
    load_samples(client)
    s = client.get("/api/settings").json()
    assert s["answer_language"] == "auto" and s["ai_connected"] is False and "model" not in json.dumps(s).lower()
    assert client.put("/api/settings", json={"detail": "novel"}).status_code == 422
    assert client.put("/api/settings", json={"max_sources": 4}).status_code == 422
    assert client.put("/api/settings", json={"answer_language": "fr", "max_sources": 3}).json()["max_sources"] == 3
    r = client.post("/api/chat", json={"question": "What is the torque for M8 base bolts?"}).json()
    assert r["answer"].startswith("D'après") and len(r["sources"]) <= 3


def test_oversized_upload_rejected_up_front(tmp_path):
    with make_client(tmp_path, max_upload_mb=1) as c:
        r = c.post("/api/documents", content=b"x" * (12 * 1024 * 1024), headers={"content-type": "multipart/form-data; boundary=b"})
        assert r.status_code == 413 and "too large" in r.json()["detail"]
        too_many = c.post("/api/documents", files=[("files", (f"{i}.txt", b"hello world")) for i in range(11)])
        assert too_many.status_code == 422 and "at most" in too_many.json()["detail"]


def test_access_code(tmp_path):
    with make_client(tmp_path, access_code="s3cret") as c:
        assert c.get("/api/auth/status").json() == {"required": True}
        assert c.get("/api/documents").status_code == 401
        assert c.post("/api/auth/login", json={"code": "nope"}).status_code == 401
        assert c.post("/api/auth/login", json={"code": "s3cret"}).status_code == 200
        assert c.get("/api/documents", headers={"X-Access-Code": "s3cret"}).status_code == 200
        assert c.get("/api/health").status_code == 200


def test_internal_errors_never_leak(tmp_path, monkeypatch):
    with make_client(tmp_path) as c:
        blank = c.post("/api/chat", json={"question": "  "})
        assert blank.status_code == 422 and blank.json()["detail"] == "Please type a question."
        def boom(*a, **k): raise RuntimeError("/srv/secret/path chromadb exploded")
        monkeypatch.setattr(c.app.state.rm, "ask", boom)
        r = c.post("/api/chat", json={"question": "hello there?"})
        assert r.status_code == 500 and "secret" not in r.text and "Traceback" not in r.text
        assert r.json()["detail"].startswith("Something went wrong")
        assert c.post("/api/chat", json={"question": 5}).json()["detail"].startswith("Some of the information")


def test_spa_serving(tmp_path):
    dist = tmp_path / "dist"; (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<html>app</html>"); (dist / "assets" / "a.js").write_text("x=1")
    (tmp_path / "secret.txt").write_text("nope")
    with make_client(tmp_path / "data", frontend_dist=dist) as c:
        assert c.get("/documents").text == "<html>app</html>"          # client-side route
        assert c.get("/assets/a.js").text == "x=1"
        assert c.get("/api/does-not-exist").status_code == 404
        assert "nope" not in c.get("/..%2fsecret.txt").text and "nope" not in c.get("/../secret.txt").text


# ---------- LLM path through a local OpenAI-compatible (Groq protocol) server -----------------------
from fake_llm_server import ANSWER, FakeGroq  # noqa: E402


def test_groq_provider_streams_tokens_end_to_end(tmp_path):
    srv = HTTPServer(("127.0.0.1", 0), FakeGroq)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        with make_client(tmp_path, llm_provider="groq", llm_api_key="gsk_test", llm_base_url=f"http://127.0.0.1:{srv.server_port}/openai/v1") as c:
            assert c.get("/api/settings").json()["ai_connected"] is True
            load_samples(c)
            evs = sse(c.post("/api/chat/stream", json={"question": "torque M8 bolts?"}))
            tokens = [e["text"] for e in evs if e["type"] == "token"]
            assert len(tokens) >= 3 and "".join(tokens) == ANSWER          # real incremental deltas
            final = evs[-1]["result"]
            assert final["answer"] == ANSWER and final["generation_mode"] == "llm" and final["unverified"] == 0
            assert any(p.endswith("/openai/v1/chat/completions") and auth == "Bearer gsk_test" for p, auth, _ in FakeGroq.log)
            assert any(streamed for _, _, streamed in FakeGroq.log)
    finally:
        srv.shutdown()


def test_documents_indexed_by_the_old_version_still_show_up_and_can_be_removed(tmp_path):
    from app.services import RoboMind
    s = Settings(data_dir=tmp_path, embedding_backend="hashing", reranker_backend="lexical", frontend_dist=tmp_path / "no-ui")
    legacy = RoboMind(s)                                             # old flow: synchronous ingest, no registry entry
    legacy.ingest("default", "RA200_maintenance_manual.txt", (SAMPLES / "RA200_maintenance_manual.txt").read_bytes())
    (tmp_path / "documents.json").unlink(missing_ok=True)
    with TestClient(create_app(s), raise_server_exceptions=False) as c:
        docs = c.get("/api/documents").json()
        assert [d["name"] for d in docs] == ["RA200_maintenance_manual.txt"] and docs[0]["status"] == "ready"
        assert "24" in c.post("/api/chat", json={"question": "torque for M8 base bolts?"}).json()["answer"]
        assert c.delete(f"/api/documents/{docs[0]['id']}").status_code == 200
        assert c.get("/api/documents").json() == []
