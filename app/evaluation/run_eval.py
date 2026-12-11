"""CLI: python -m app.evaluation.run_eval [--k 5] [--no-generation] [--out docs/evaluation_report.md]"""
import argparse
from pathlib import Path

from ..services import RoboMind
from .runner import ROOT, render_report, run_evaluation


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--k", type=int, default=5)
    ap.add_argument("--no-generation", action="store_true")
    ap.add_argument("--out", default=str(ROOT / "docs" / "evaluation_report.md"))
    a = ap.parse_args()
    res = run_evaluation(RoboMind(), k=a.k, with_generation=not a.no_generation)
    Path(a.out).write_text(render_report(res), encoding="utf-8")
    print(render_report(res))


if __name__ == "__main__":
    main()
