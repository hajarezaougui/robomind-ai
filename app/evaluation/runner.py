"""Evaluation runner: retrieval ablation (P@K, R@K, MRR), generation quality, abstention, latency."""
import json
import time
from datetime import datetime, timezone
from pathlib import Path

from ..rag.retriever import MODES
from ..rag.store import StoreError
from .metrics import keyword_recall, mean, percentile, precision_at_k, recall_at_k, reciprocal_rank

ROOT = Path(__file__).resolve().parents[2]
EVAL_SET = ROOT / "data" / "evaluation" / "eval_set.json"
SAMPLE_DIR = ROOT / "data" / "sample_docs"
KS = (1, 3, 5)


def ensure_eval_collection(rm, name: str):
    rm.store.create_collection(name)
    have = {d["name"] for d in rm.store.list_documents(name)}
    for f in sorted(SAMPLE_DIR.iterdir()):
        if f.suffix.lower() in (".pdf", ".txt", ".docx") and f.name not in have:
            try:
                rm.ingest(name, f.name, f.read_bytes())
            except StoreError:
                pass


def _judge(rm, q, res):
    """Optional LLM-as-judge (only when an LLM is configured). Returns (faithfulness, relevance) in [0,1] or None."""
    if not rm.llm.available or not res["sources"]:
        return None
    try:
        out = rm.llm.complete_json(
            'Grade the ANSWER. Return {"faithfulness": 0-1 (share of statements supported by SOURCES), '
            '"relevance": 0-1 (how directly it answers the QUESTION)}.',
            f"QUESTION: {q['question']}\n\nSOURCES:\n" + "\n---\n".join(s["text"] for s in res["sources"]) + f"\n\nANSWER:\n{res['answer']}")
        return float(out["faithfulness"]), float(out["relevance"])
    except Exception:
        return None


def run_evaluation(rm, k: int = 5, with_generation: bool = True, eval_set: Path = EVAL_SET) -> dict:
    spec = json.loads(eval_set.read_text(encoding="utf-8"))
    col = spec["collection"]
    ensure_eval_collection(rm, col)
    qs = spec["questions"]
    answerable = [q for q in qs if q.get("answerable", True)]
    unanswerable = [q for q in qs if not q.get("answerable", True)]
    ks = sorted({*KS, k})

    # ---- retrieval ablation ------------------------------------------------------------------
    retrieval: dict[str, dict] = {}
    for mode in MODES:
        rows = []
        for q in answerable:
            t0 = time.perf_counter()
            res = [r.to_dict() for r in rm.retriever.search(q["question"], col, top_k=max(ks), mode=mode)]
            rows.append({"id": q["id"], "lang": q["lang"], "ms": (time.perf_counter() - t0) * 1000, "mrr": reciprocal_rank(res, q),
                         **{f"p@{x}": precision_at_k(res, q, x) for x in ks}, **{f"r@{x}": recall_at_k(res, q, x) for x in ks}})
        agg = {m: round(mean(r[m] for r in rows), 3) for m in rows[0] if m not in ("id", "lang")}
        agg["by_lang"] = {lang: {f"r@{k}": round(mean(r[f"r@{k}"] for r in rows if r["lang"] == lang), 3),
                                 "mrr": round(mean(r["mrr"] for r in rows if r["lang"] == lang), 3)} for lang in ("en", "fr")}
        retrieval[mode] = agg

    # ---- end-to-end generation ----------------------------------------------------------------
    gen = None
    if with_generation:
        per_q, lat = [], []
        for q in qs:
            res = rm.ask(q["question"], col, top_k=k, persist=False)
            lat.append(res["latency_ms"])
            claims = res["claims"]
            row = {"id": q["id"], "lang": q["lang"], "question": q["question"], "answerable": q.get("answerable", True),
                   "path": " > ".join(res["path"]), "latency_ms": res["latency_ms"], "confidence": res["confidence"],
                   "abstained": res["path"][-1] == "insufficient", "flagged_missing": "ℹ" in res["answer"] or "⚠" in res["answer"],
                   "faithfulness": round(mean(c["supported"] for c in claims), 3) if claims else None,
                   "answer_keyword_recall": round(keyword_recall(res["answer"], q["expected_keywords"]), 3) if q.get("answerable", True) else None,
                   "answer": res["answer"]}
            j = _judge(rm, q, res)
            if j:
                row["judge_faithfulness"], row["judge_relevance"] = j
            per_q.append(row)
        ans_rows = [r for r in per_q if r["answerable"]]
        un_rows = [r for r in per_q if not r["answerable"]]
        gen = {
            "faithfulness": round(mean(r["faithfulness"] for r in ans_rows if r["faithfulness"] is not None), 3),
            "answer_relevance_keyword_recall": round(mean(r["answer_keyword_recall"] for r in ans_rows), 3),
            "judge_faithfulness": round(mean(r["judge_faithfulness"] for r in per_q if "judge_faithfulness" in r), 3) if any("judge_faithfulness" in r for r in per_q) else None,
            "judge_relevance": round(mean(r["judge_relevance"] for r in per_q if "judge_relevance" in r), 3) if any("judge_relevance" in r for r in per_q) else None,
            "false_abstention_rate": round(mean(r["abstained"] for r in ans_rows), 3),
            "false_flag_rate": round(mean(r["flagged_missing"] for r in ans_rows), 3),
            "unanswerable_handled_rate": round(mean(r["abstained"] or r["flagged_missing"] for r in un_rows), 3) if un_rows else None,
            "latency_ms": {"mean": round(mean(lat)), "p50": round(percentile(lat, .5)), "p95": round(percentile(lat, .95))},
            "per_question": per_q,
        }

    result = {"timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"), "k": k, "n_answerable": len(answerable),
              "n_unanswerable": len(unanswerable),
              "config": {"embedder": rm.embedder.name, "reranker": rm.reranker.name, "llm": rm.llm.label,
                         "chunk_size": rm.s.chunk_size, "chunk_overlap": rm.s.chunk_overlap, "min_relevance": rm.s.min_relevance},
              "retrieval": retrieval, "generation": gen}
    (rm.s.data_dir / "eval_latest.json").write_text(json.dumps(result, ensure_ascii=False, indent=1))
    return result


def load_latest(rm) -> dict | None:
    p = rm.s.data_dir / "eval_latest.json"
    return json.loads(p.read_text()) if p.exists() else None


def render_report(r: dict) -> str:
    c, g, k = r["config"], r["generation"], r["k"]
    L = [f"# RoboMind AI — Evaluation Report", "", f"_Generated {r['timestamp']} by `python -m app.evaluation.run_eval`._", "",
         "## Configuration", "", f"- Embedder: `{c['embedder']}`", f"- Reranker: `{c['reranker']}`", f"- LLM: `{c['llm']}`",
         f"- Chunking: {c['chunk_size']} chars / {c['chunk_overlap']} overlap; abstention threshold {c['min_relevance']}",
         f"- Eval set: {r['n_answerable']} answerable questions (10 EN, 8 FR) + {r['n_unanswerable']} unanswerable; 4 sample documents (TXT, DOCX, 2 PDF)", "",
         "## Retrieval (answerable questions)", "", f"| Mode | P@1 | P@3 | P@{k} | R@1 | R@3 | R@{k} | MRR |", "|---|---|---|---|---|---|---|---|"]
    for mode, m in r["retrieval"].items():
        L.append(f"| {mode} | {m['p@1']} | {m['p@3']} | {m[f'p@{k}']} | {m['r@1']} | {m['r@3']} | {m[f'r@{k}']} | {m['mrr']} |")
    L += ["", "Precision@K has a ceiling below 1.0 on this set because most questions have exactly one relevant chunk "
          f"(P@{k} ≤ 0.2 when one relevant chunk exists), so compare modes by Recall@K and MRR as well.", ""]
    if g:
        L += ["## End-to-end answer quality", "", "| Metric | Value |", "|---|---|",
              f"| Faithfulness (claims supported by cited sources, rule-based) | {g['faithfulness']} |",
              f"| Answer relevance (expected-keyword recall) | {g['answer_relevance_keyword_recall']} |"]
        if g["judge_faithfulness"] is not None:
            L += [f"| LLM-judge faithfulness | {g['judge_faithfulness']} |", f"| LLM-judge relevance | {g['judge_relevance']} |"]
        L += [f"| False abstention rate (answerable but refused) | {g['false_abstention_rate']} |",
              f"| False warnings (ℹ/⚠) on answerable questions | {g['false_flag_rate']} |",
              f"| Unanswerable handled (abstained or flagged) | {g['unanswerable_handled_rate']} |",
              f"| Latency mean / p50 / p95 (ms) | {g['latency_ms']['mean']} / {g['latency_ms']['p50']} / {g['latency_ms']['p95']} |", "",
              "## Per-question results", "", "| ID | Path | Faithful. | Keyword recall | Conf. | Abstained | Flagged | ms |", "|---|---|---|---|---|---|---|---|"]
        for q in g["per_question"]:
            L.append(f"| {q['id']} | {q['path']} | {q['faithfulness']} | {q['answer_keyword_recall']} | {q['confidence']} | {q['abstained']} | {q['flagged_missing']} | {q['latency_ms']} |")
    return "\n".join(L) + "\n"
