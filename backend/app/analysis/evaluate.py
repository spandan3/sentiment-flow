"""Measure the sentiment model on a hand-labelled set of support-call utterances.

    python -m app.analysis.evaluate

Compares stock VADER with VADER + the support-domain lexicon on
``eval/support_utterances.csv`` (120 lines, 40 per class, written for this
project and labelled by hand). It is a small sanity check, not a benchmark.
"""

from __future__ import annotations

import csv
from pathlib import Path

from .sentiment import label, score

DATA = Path(__file__).resolve().parents[2] / "eval" / "support_utterances.csv"
LABELS = ["negative", "neutral", "positive"]


def evaluate(domain: bool, path: Path = DATA) -> dict:
    with path.open(newline="") as fh:
        rows = list(csv.DictReader(fh))
    pairs = [(r["label"], label(score(r["text"], domain=domain))) for r in rows]
    accuracy = sum(t == p for t, p in pairs) / len(pairs)
    f1s = {}
    for c in LABELS:
        tp = sum(t == c and p == c for t, p in pairs)
        fp = sum(t != c and p == c for t, p in pairs)
        fn = sum(t == c and p != c for t, p in pairs)
        prec = tp / (tp + fp) if tp + fp else 0.0
        rec = tp / (tp + fn) if tp + fn else 0.0
        f1s[c] = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
    return {"n": len(pairs), "accuracy": accuracy, "macro_f1": sum(f1s.values()) / 3, "f1": f1s}


def main() -> None:
    for name, domain in [("VADER (stock)", False), ("VADER + support lexicon", True)]:
        r = evaluate(domain)
        per = "  ".join(f"{c} F1 {r['f1'][c]:.2f}" for c in LABELS)
        print(
            f"{name:<26} n={r['n']}  accuracy {r['accuracy']:.1%}  macro-F1 {r['macro_f1']:.3f}  ({per})"
        )


if __name__ == "__main__":
    main()
