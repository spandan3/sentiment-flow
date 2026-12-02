"""Utterance-level sentiment with VADER plus a customer-support lexicon.

VADER is a rule-based model: no download, no GPU, a few milliseconds per call.
Out of the box it misses vocabulary that matters in support calls ("overcharged",
"cancel", "outage" read as neutral), so we add a small domain lexicon on top.
See ``python -m app.analysis.evaluate`` for how much that helps.
"""

from __future__ import annotations

from functools import lru_cache

from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer

POSITIVE_THRESHOLD = 0.05
NEGATIVE_THRESHOLD = -0.05

# Valence on VADER's -4..+4 scale.
SUPPORT_LEXICON: dict[str, float] = {
    # problems and friction
    "overcharged": -2.6,
    "overbilled": -2.4,
    "double-charged": -2.4,
    "charged": -0.6,
    "outage": -2.0,
    "down": -0.8,
    "dropped": -1.2,
    "dropping": -1.2,
    "disconnected": -1.6,
    "cancel": -1.6,
    "cancelling": -1.6,
    "canceling": -1.6,
    "cancellation": -1.2,
    "unacceptable": -2.8,
    "ridiculous": -2.4,
    "useless": -2.4,
    "nightmare": -2.8,
    "escalate": -1.2,
    "supervisor": -0.8,
    "manager": -0.4,
    "complaint": -1.8,
    "waiting": -0.8,
    "waited": -1.0,
    "again": -0.4,
    "still": -0.5,
    "nobody": -0.8,
    "late": -1.0,
    "delayed": -1.4,
    "missing": -1.2,
    "lost": -1.4,
    "wrong": -1.6,
    "error": -1.2,
    "fails": -1.6,
    "failing": -1.6,
    "glitch": -1.2,
    "bug": -1.0,
    "refund": -0.4,
    "fee": -0.6,
    "fees": -0.6,
    "hidden": -0.8,
    "switching": -1.0,
    "competitor": -0.8,
    "hung": -1.0,
    "transferred": -0.6,
    "runaround": -2.4,
    # resolution and goodwill
    "resolved": 2.0,
    "fixed": 1.8,
    "sorted": 1.4,
    "working": 1.2,
    "works": 1.2,
    "credited": 1.6,
    "credit": 0.8,
    "refunded": 1.6,
    "waived": 1.6,
    "reimbursed": 1.4,
    "appreciate": 2.0,
    "lifesaver": 2.6,
    "patience": 1.2,
    "helpful": 2.0,
    "understand": 0.6,
    "apologize": 0.6,
    "sorry": -0.3,
    "glad": 2.0,
}


@lru_cache
def get_analyzer(domain: bool = True) -> SentimentIntensityAnalyzer:
    analyzer = SentimentIntensityAnalyzer()
    if domain:
        analyzer.lexicon.update(SUPPORT_LEXICON)
    return analyzer


def score(text: str, domain: bool = True) -> float:
    """Compound sentiment in [-1, 1]."""
    return round(get_analyzer(domain).polarity_scores(text)["compound"], 4)


def label(compound: float) -> str:
    if compound >= POSITIVE_THRESHOLD:
        return "positive"
    if compound <= NEGATIVE_THRESHOLD:
        return "negative"
    return "neutral"
