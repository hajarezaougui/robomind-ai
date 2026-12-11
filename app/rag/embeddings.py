"""Embedding backends. Sentence Transformers is the primary backend; a deterministic hashing embedder
(word/bigram/char-trigram feature hashing) is the offline fallback so the app and tests run without model downloads."""
import logging
import math
import zlib
from typing import Protocol

from ..config import Settings
from ..text_utils import tokenize

log = logging.getLogger(__name__)


class Embedder(Protocol):
    name: str
    def embed(self, texts: list[str]) -> list[list[float]]: ...


class HashingEmbedder:
    DIM = 2048

    def __init__(self):
        self.name = f"hashing-v1-{self.DIM}"

    def _vec(self, text: str) -> list[float]:
        v = [0.0] * self.DIM
        toks = tokenize(text)

        def add(feat: str, w: float):
            h = zlib.crc32(feat.encode())
            v[h % self.DIM] += w if (h >> 16) & 1 else -w

        for t in toks:
            add("w:" + t, 1.0)
            if len(t) >= 4:
                for i in range(len(t) - 2):
                    add("c:" + t[i:i + 3], 0.25)
        for a, b in zip(toks, toks[1:]):
            add(f"b:{a}_{b}", 0.7)
        v = [math.copysign(math.log1p(abs(x)), x) for x in v]
        n = math.sqrt(sum(x * x for x in v)) or 1.0
        return [x / n for x in v]

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [self._vec(t) for t in texts]


class SentenceTransformerEmbedder:
    def __init__(self, model_name: str):
        from sentence_transformers import SentenceTransformer  # heavy import, kept lazy

        self.model = SentenceTransformer(model_name)
        self.name = f"st:{model_name}"

    def embed(self, texts: list[str]) -> list[list[float]]:
        return self.model.encode(texts, normalize_embeddings=True, batch_size=32, show_progress_bar=False).tolist()


def get_embedder(s: Settings) -> Embedder:
    if s.embedding_backend in ("auto", "sentence-transformers"):
        try:
            emb = SentenceTransformerEmbedder(s.embedding_model)
            log.info("Embedder: %s", emb.name)
            return emb
        except Exception as e:  # ImportError, network/model errors
            if s.embedding_backend == "sentence-transformers":
                raise
            log.warning("Sentence Transformers unavailable (%s: %s); using hashing embedder.", type(e).__name__, str(e)[:120])
    return HashingEmbedder()
