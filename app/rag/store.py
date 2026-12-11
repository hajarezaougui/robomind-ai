"""ChromaDB persistence: one Chroma collection per user collection, chunk metadata carries doc/page/section."""
import re
import threading
from collections import defaultdict

import chromadb

from ..config import Settings

PREFIX = "rm_"
NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{1,39}$")


class StoreError(ValueError):
    pass


class NotFound(StoreError):
    pass


class VectorStore:
    def __init__(self, settings: Settings, embedder_name: str):
        path = settings.data_dir / "chroma"
        path.mkdir(parents=True, exist_ok=True)
        self.client = chromadb.PersistentClient(path=str(path), settings=chromadb.Settings(anonymized_telemetry=False))
        self.embedder_name = embedder_name
        self._lock = threading.Lock()
        self._versions: dict[str, int] = defaultdict(int)

    # -- collections ---------------------------------------------------------------------------
    def create_collection(self, name: str):
        if not NAME_RE.match(name):
            raise StoreError("Collection names must be 2-40 characters: letters, digits, '_' or '-'.")
        col = self.client.get_or_create_collection(
            PREFIX + name, metadata={"hnsw:space": "cosine", "embedder": self.embedder_name}
        )
        if col.metadata.get("embedder") != self.embedder_name:
            raise StoreError(
                f"Collection '{name}' was built with embedder '{col.metadata.get('embedder')}', "
                f"but the active embedder is '{self.embedder_name}'. Re-create the collection or switch back."
            )
        return col

    def _col(self, name: str):
        try:
            col = self.client.get_collection(PREFIX + name)
        except Exception as e:
            raise NotFound(f"Collection '{name}' does not exist.") from e
        if col.metadata.get("embedder") != self.embedder_name:
            raise StoreError(f"Collection '{name}' was built with a different embedder ({col.metadata.get('embedder')}).")
        return col

    def exists(self, name: str) -> bool:
        return any(c.name == PREFIX + name for c in self.client.list_collections())

    def delete_collection(self, name: str):
        self._col(name)
        self.client.delete_collection(PREFIX + name)
        self._versions[name] += 1

    def list_collections(self) -> list[dict]:
        out = []
        for c in self.client.list_collections():
            if c.name.startswith(PREFIX):
                name = c.name[len(PREFIX):]
                out.append({"name": name, "chunks": c.count(), "documents": len(self.list_documents(name, _unchecked=True))})
        return sorted(out, key=lambda x: x["name"])

    # -- documents -----------------------------------------------------------------------------
    def add_document(self, collection: str, doc_id: str, doc_name: str, chunks, embeddings, extra: dict):
        col = self._col(collection)
        with self._lock:
            col.upsert(
                ids=[f"{doc_id}:{c.index}" for c in chunks],
                documents=[c.text for c in chunks],
                embeddings=embeddings,
                metadatas=[{"doc_id": doc_id, "doc_name": doc_name, "page": c.page if c.page is not None else -1,
                            "section": c.section, "chunk_index": c.index, **extra} for c in chunks],
            )
            self._versions[collection] += 1

    def list_documents(self, collection: str, _unchecked: bool = False) -> list[dict]:
        col = self.client.get_collection(PREFIX + collection) if _unchecked else self._col(collection)
        data = col.get(include=["metadatas"])
        docs: dict[str, dict] = {}
        for m in data["metadatas"]:
            d = docs.setdefault(m["doc_id"], {"doc_id": m["doc_id"], "name": m["doc_name"], "chunks": 0,
                                              "pages": set(), "uploaded_at": m.get("uploaded_at", ""),
                                              "size_kb": m.get("size_kb", 0)})
            d["chunks"] += 1
            if m["page"] >= 0:
                d["pages"].add(m["page"])
        return sorted(({**d, "pages": len(d["pages"])} for d in docs.values()), key=lambda d: d["name"])

    def delete_document(self, collection: str, doc_id: str) -> int:
        col = self._col(collection)
        ids = col.get(where={"doc_id": doc_id})["ids"]
        if not ids:
            raise NotFound(f"Document '{doc_id}' not found in '{collection}'.")
        with self._lock:
            col.delete(ids=ids)
            self._versions[collection] += 1
        return len(ids)

    # -- retrieval -----------------------------------------------------------------------------
    def all_chunks(self, collection: str):
        d = self._col(collection).get(include=["documents", "metadatas"])
        return d["ids"], d["documents"], d["metadatas"]

    def query(self, collection: str, embedding: list[float], n: int, doc_ids: list[str] | None = None):
        col = self._col(collection)
        n = min(n, col.count())
        if n == 0:
            return []
        where = {"doc_id": {"$in": list(doc_ids)}} if doc_ids else None
        r = col.query(query_embeddings=[embedding], n_results=n, where=where, include=["documents", "metadatas", "distances"])
        return [(i, doc, m, 1.0 - dist) for i, doc, m, dist in zip(r["ids"][0], r["documents"][0], r["metadatas"][0], r["distances"][0])]

    def version(self, collection: str) -> tuple:
        return (collection, self._versions[collection], self._col(collection).count())
