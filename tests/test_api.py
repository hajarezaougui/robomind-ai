import pytest
from conftest import SAMPLES
from fastapi.testclient import TestClient

from app.api.main import create_app
from app.config import Settings


@pytest.fixture()
def client(tmp_path):
    s = Settings(data_dir=tmp_path, embedding_backend="hashing", reranker_backend="lexical", max_upload_mb=1, frontend_dist=tmp_path / "no-ui")
    with TestClient(create_app(s)) as c:
        yield c


def up(c, name, data=None, col="default"):
    data = data if data is not None else (SAMPLES / name).read_bytes()
    return c.post(f"/api/collections/{col}/documents", files=[("files", (name, data))])


def test_health_and_graph(client):
    h = client.get("/api/health").json()
    assert h["status"] == "ok" and "embedder" not in h
    g = client.get("/api/graph").json()
    assert {"supervisor", "rag", "analysis", "technical", "verification"} <= set(g["nodes"])


def test_full_flow(client):
    for f in ("RA200_maintenance_manual.txt", "SM40_guide_servo_fr.pdf"):
        assert up(client, f).status_code == 201
    docs = client.get("/api/collections/default/documents").json()
    assert {d["name"] for d in docs} == {"RA200_maintenance_manual.txt", "SM40_guide_servo_fr.pdf"}
    r = client.post("/api/chat", json={"question": "What is the torque for M8 base bolts?", "collection": "default"}).json()
    assert "24" in r["answer"] and r["sources"][0]["page"] is None and r["latency_ms"] >= 0
    # follow-up in same conversation is rewritten using history
    r2 = client.post("/api/chat", json={"question": "and for M6?", "collection": "default", "conversation_id": r["conversation_id"]}).json()
    assert "10" in r2["answer"]
    conv = client.get(f"/api/conversations/{r['conversation_id']}").json()
    assert len(conv["messages"]) == 4
    assert client.delete(f"/api/conversations/{r['conversation_id']}").status_code == 200
    assert client.get(f"/api/conversations/{r['conversation_id']}").status_code == 404
    pdf_id = next(d["doc_id"] for d in docs if d["name"].endswith(".pdf"))
    assert client.delete(f"/api/collections/default/documents/{pdf_id}").status_code == 200
    assert len(client.get("/api/collections/default/documents").json()) == 1


def test_validation_errors(client):
    assert client.post("/api/chat", json={"question": "", "collection": "default"}).status_code == 422
    assert client.post("/api/chat", json={"question": "x" * 2001, "collection": "default"}).status_code == 422
    assert client.post("/api/chat", json={"question": "hi there?", "collection": "nope"}).status_code == 404
    assert client.post("/api/collections", json={"name": "bad name!"}).status_code == 422
    assert up(client, "x.exe", b"abc").status_code == 422
    assert up(client, "empty.txt", b"").status_code == 422
    assert up(client, "big.txt", b"a " * 600_000).status_code == 422          # > 1 MB limit
    assert up(client, "broken.pdf", b"%PDF-1.4 garbage").status_code == 422
    assert up(client, "a.txt", b"x", col="missing").status_code == 404
    assert client.get("/api/conversations/../../etc/passwd").status_code in (404, 422)


def test_duplicates_and_collections(client):
    assert up(client, "RA200_maintenance_manual.txt").status_code == 201
    assert up(client, "RA200_maintenance_manual.txt").status_code == 422        # all files rejected: already indexed
    assert client.post("/api/collections", json={"name": "plant-2"}).status_code == 201
    names = {c["name"] for c in client.get("/api/collections").json()}
    assert names == {"default", "plant-2"}
    assert client.delete("/api/collections/plant-2").status_code == 200
    assert client.delete("/api/collections/plant-2").status_code == 404
