"""Pure metric functions (unit-tested)."""
import math

from ..text_utils import normalize


def chunk_is_relevant(chunk: dict, q: dict) -> bool:
    text = normalize(chunk["text"])
    return chunk["doc_name"] == q["doc"] and any(normalize(p) in text for p in q["gold_phrases"])


def precision_at_k(chunks: list[dict], q: dict, k: int) -> float:
    return sum(chunk_is_relevant(c, q) for c in chunks[:k]) / k


def recall_at_k(chunks: list[dict], q: dict, k: int) -> float:
    """Share of gold facts (phrases) present in at least one of the top-k chunks."""
    top = [normalize(c["text"]) for c in chunks[:k] if c["doc_name"] == q["doc"]]
    return sum(any(normalize(p) in t for t in top) for p in q["gold_phrases"]) / len(q["gold_phrases"])


def reciprocal_rank(chunks: list[dict], q: dict) -> float:
    for i, c in enumerate(chunks, 1):
        if chunk_is_relevant(c, q):
            return 1 / i
    return 0.0


def keyword_recall(answer: str, keywords: list[str]) -> float:
    a = normalize(answer).replace(",", ".")
    return sum(normalize(k) in a for k in keywords) / len(keywords) if keywords else 1.0


def percentile(xs: list[float], p: float) -> float:
    if not xs:
        return 0.0
    xs = sorted(xs)
    i = (len(xs) - 1) * p
    lo, hi = math.floor(i), math.ceil(i)
    return xs[lo] + (xs[hi] - xs[lo]) * (i - lo)


def mean(xs) -> float:
    xs = list(xs)
    return sum(xs) / len(xs) if xs else 0.0
