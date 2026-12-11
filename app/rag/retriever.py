"""Hybrid retrieval: dense (Chroma) + BM25, fused with Reciprocal Rank Fusion, then reranked."""
import math
from dataclasses import asdict, dataclass

from rank_bm25 import BM25Okapi

from ..config import Settings
from ..text_utils import tokenize

MODES = ("semantic", "bm25", "hybrid", "hybrid_rerank")
RRF_K = 60


@dataclass
class RetrievedChunk:
    id: str
    text: str
    doc_id: str
    doc_name: str
    page: int | None
    section: str
    semantic: float = 0.0
    bm25: float = 0.0
    fused: float = 0.0
    rerank: float = 0.0
    relevance: float = 0.0

    def to_dict(self) -> dict:
        return asdict(self)


class _Index:
    def __init__(self, ids, texts, metas):
        self.ids, self.texts, self.metas = ids, texts, metas
        self.pos = {i: n for n, i in enumerate(ids)}
        toks = [tokenize(t) for t in texts]
        self.bm25 = BM25Okapi(toks) if toks else None
        df: dict[str, int] = {}
        for t in toks:
            for w in set(t):
                df[w] = df.get(w, 0) + 1
        self.doc_tokens: dict[str, set] = {}
        for t, m in zip(toks, metas):
            self.doc_tokens.setdefault(m["doc_id"], set()).update(t)
        self.n = len(toks)
        self._idf = {w: math.log(1 + (self.n - c + 0.5) / (c + 0.5)) for w, c in df.items()}
        self._unseen = 0.5 * math.log(1 + self.n + 0.5)  # unseen terms: informative, but don't dominate

    def idf(self, term: str) -> float:
        return self._idf.get(term, self._unseen)

    def doc_has(self, doc_id: str, c) -> bool:
        from ..text_utils import concept_hit
        return concept_hit(c, self.doc_tokens.get(doc_id, set()))

    def scope_concepts(self, question: str) -> list:
        """Identifier-like question terms (letters AND digits: 'n5', 'ra-200', 'e402') found in exactly ONE document of the
        collection. They scope the question to that document. Needs at least two documents to be meaningful."""
        import re
        from ..text_utils import concepts
        if len(self.doc_tokens) < 2:
            return []
        ident = lambda c: re.search(r"[a-z]", c[0]) and re.search(r"\d", c[0])
        return [c for c in concepts(question) if ident(c) and sum(self.doc_has(d, c) for d in self.doc_tokens) == 1]

    def cw(self, c) -> float:
        """Weight of a concept (whole, parts): idf of the whole token, else the best part."""
        if c[0] in self._idf or not c[1]:
            return self.idf(c[0])
        return max(self.idf(p) for p in c[1])

    def bm25_top(self, query: str, n: int, allowed: set | None = None):
        q = tokenize(query)
        if not q or not self.bm25:
            return []
        scores = self.bm25.get_scores(q)
        order = sorted(range(len(scores)), key=lambda i: -scores[i])[:n]
        if allowed is not None:
            order = [i for i in sorted(range(len(scores)), key=lambda i: -scores[i]) if self.metas[i]["doc_id"] in allowed][:n]
        return [(self.ids[i], float(scores[i])) for i in order if scores[i] > 0]


def _page(m):
    return None if m.get("page", -1) < 0 else int(m["page"])


class Retriever:
    def __init__(self, store, embedder, reranker, settings: Settings):
        self.store, self.embedder, self.reranker, self.s = store, embedder, reranker, settings
        self._cache: dict[str, tuple[tuple, _Index]] = {}

    def index(self, collection: str) -> _Index:
        ver = self.store.version(collection)
        hit = self._cache.get(collection)
        if hit and hit[0] == ver:
            return hit[1]
        idx = _Index(*self.store.all_chunks(collection))
        self._cache[collection] = (ver, idx)
        return idx

    def overview(self, collection: str, doc_ids: list[str] | None = None, per_doc: int = 4, max_docs: int = 4) -> list[RetrievedChunk]:
        """Representative passages for broad questions ("what is this document / what's the robot called / summarise"):
        the opening passage (title, identity table) plus passages spread evenly through each document."""
        idx = self.index(collection)
        allowed = set(doc_ids) if doc_ids else None
        by_doc: dict[str, list[tuple[int, str]]] = {}
        for cid, m in zip(idx.ids, idx.metas):
            if allowed is None or m["doc_id"] in allowed:
                by_doc.setdefault(m["doc_id"], []).append((int(m.get("chunk_index", 0)), cid))
        out = []
        for lst in list(by_doc.values())[:max_docs]:
            lst.sort()
            n = len(lst)
            picks = sorted({0, *(round(i * (n - 1) / max(per_doc - 1, 1)) for i in range(per_doc))})[:per_doc]
            for k in picks:
                cid = lst[k][1]
                pos = idx.pos[cid]
                m = idx.metas[pos]
                out.append(RetrievedChunk(cid, idx.texts[pos], m["doc_id"], m["doc_name"], _page(m), m.get("section", ""), relevance=0.5))
        return out

    def search(self, queries: str | list[str], collection: str, top_k: int | None = None,
               mode: str = "hybrid_rerank", doc_ids: list[str] | None = None) -> list[RetrievedChunk]:
        if mode not in MODES:
            raise ValueError(f"mode must be one of {MODES}")
        queries = [q for q in ([queries] if isinstance(queries, str) else queries) if q.strip()]
        top_k = top_k or self.s.top_k
        idx = self.index(collection)
        if not idx.ids or not queries:
            return []
        recs: dict[str, RetrievedChunk] = {}
        allowed = set(doc_ids) if doc_ids else None

        def rec(cid: str) -> RetrievedChunk:
            if cid not in recs:
                n = idx.pos[cid]
                m = idx.metas[n]
                recs[cid] = RetrievedChunk(cid, idx.texts[n], m["doc_id"], m["doc_name"], _page(m), m.get("section", ""))
            return recs[cid]

        for q in queries:
            if mode != "bm25":
                hits = self.store.query(collection, self.embedder.embed([q])[0], self.s.candidate_k, doc_ids)
                for rank, (cid, _, _, sim) in enumerate(hits):
                    r = rec(cid)
                    r.semantic = max(r.semantic, sim)
                    r.fused += 1 / (RRF_K + rank + 1)
            if mode != "semantic":
                for rank, (cid, sc) in enumerate(idx.bm25_top(q, self.s.candidate_k, allowed)):
                    r = rec(cid)
                    r.bm25 = max(r.bm25, sc)
                    r.fused += 1 / (RRF_K + rank + 1)

        key = {"semantic": lambda r: r.semantic, "bm25": lambda r: r.bm25}.get(mode, lambda r: r.fused)
        ranked = sorted(recs.values(), key=key, reverse=True)
        if mode == "hybrid_rerank":
            cands = ranked[: self.s.candidate_k]
            best = [0.0] * len(cands)
            for q in queries:
                for i, sc in enumerate(self.reranker.score(q, [c.text for c in cands], idx.cw)):
                    best[i] = max(best[i], sc)
            for c, sc in zip(cands, best):
                c.rerank = c.relevance = sc
            ranked = sorted(cands, key=lambda r: (r.rerank, r.fused), reverse=True)
        else:
            top = key(ranked[0]) if ranked else 1.0
            for r in ranked:
                r.relevance = key(r) / top if top else 0.0
        return ranked[:top_k]
