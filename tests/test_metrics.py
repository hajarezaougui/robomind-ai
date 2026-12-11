from app.evaluation.metrics import keyword_recall, percentile, precision_at_k, recall_at_k, reciprocal_rank

Q = {"doc": "a.txt", "gold_phrases": ["alpha fact", "beta fact"]}
C = [{"doc_name": "b.txt", "text": "alpha fact"}, {"doc_name": "a.txt", "text": "xx ALPHA fact xx"},
     {"doc_name": "a.txt", "text": "nothing"}, {"doc_name": "a.txt", "text": "the beta fact"}]


def test_retrieval_metrics():
    assert precision_at_k(C, Q, 2) == 0.5          # wrong-doc chunk does not count
    assert recall_at_k(C, Q, 2) == 0.5 and recall_at_k(C, Q, 4) == 1.0
    assert reciprocal_rank(C, Q) == 0.5


def test_other_metrics():
    assert keyword_recall("It is 24 N·m", ["24", "grease"]) == 0.5
    assert percentile([1, 2, 3, 4, 5], 0.5) == 3 and percentile([10], 0.95) == 10
