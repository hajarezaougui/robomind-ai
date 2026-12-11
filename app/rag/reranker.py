"""Second-stage reranking. CrossEncoder (multilingual mMARCO) if available, else an IDF-weighted lexical scorer."""
import logging
import math
from typing import Callable

from ..config import Settings
from ..text_utils import concept_hit, concepts, tokenize

log = logging.getLogger(__name__)


class LexicalReranker:
    name = "lexical-idf"

    def score(self, query: str, texts: list[str], cw: Callable) -> list[float]:
        cs = concepts(query)
        q = tokenize(query)
        qbi = set(zip(q, q[1:]))
        total = sum(cw(c) for c in cs) or 1.0
        out = []
        for text in texts:
            toks = tokenize(text)
            tset = set(toks)
            cov = sum(cw(c) for c in cs if concept_hit(c, tset)) / total
            bi = len(qbi & set(zip(toks, toks[1:]))) / len(qbi) if qbi else 0.0
            out.append(0.75 * cov + 0.25 * bi if cs else 0.0)
        return out


class CrossEncoderReranker:
    def __init__(self, model_name: str):
        from sentence_transformers import CrossEncoder

        self.model = CrossEncoder(model_name)
        self.name = f"cross-encoder:{model_name}"

    def score(self, query: str, texts: list[str], idf=None) -> list[float]:
        raw = self.model.predict([(query, t) for t in texts], show_progress_bar=False)
        return [1 / (1 + math.exp(-float(x))) for x in raw]


def get_reranker(s: Settings):
    if s.reranker_backend in ("auto", "cross-encoder"):
        try:
            return CrossEncoderReranker(s.reranker_model)
        except Exception as e:
            if s.reranker_backend == "cross-encoder":
                raise
            log.warning("Cross-encoder unavailable (%s); using lexical reranker.", type(e).__name__)
    return LexicalReranker()
