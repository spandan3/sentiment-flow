"""Extractive call summary: what the customer wanted, how it felt, how it ended."""

from __future__ import annotations

import re
from collections import Counter

from .moments import MOMENT_INFO, Moment
from .transcript import Utterance

_STOPWORDS_TEXT = """
a about above after again against all am an and any are aren't as at be because been before
being below between both but by can can't cannot could couldn't did didn't do does doesn't
doing don't down during each few for from further get got had hadn't has hasn't have haven't
having he her here hers herself him himself his how i i'd i'll i'm i've if in into is isn't
it it's its itself just let's like me more most mustn't my myself no nor not now of off on
once only or other ought our ours ourselves out over own really right same she should
shouldn't so some still such than that that's the their theirs them themselves then there
there's these they they're this those through to too under until up very was wasn't we we're
we've were weren't what what's when where which while who whom why will with won't would
wouldn't yeah yes you you'd you'll you're you've your yours yourself okay ok um uh hi hello
thanks thank please sure well also one two know think want need going see said say tell told
call calling called back time day days today week sorry oh great good just actually
something anything everything there's account since last never gotten supposed keeps saying
even ever already maybe much many lot bit kind make made way thing things guess
"""
STOPWORDS = frozenset(_STOPWORDS_TEXT.split())


def _proper_nouns(text: str) -> set[str]:
    """Capitalised words that don't start a sentence: names, days, brands."""
    found = set()
    for m in re.finditer(r"(?<![.!?]\s)(?<!^)\b([A-Z][a-z]+)\b", text):
        found.add(m.group(1).lower())
    return found


def keywords(utts: list[Utterance], n: int = 6) -> list[str]:
    """Most frequent content words the customer used (agent speech is ignored)."""
    words: Counter[str] = Counter()
    names: set[str] = set()
    for u in utts:
        if u.speaker == "agent":
            continue
        names |= _proper_nouns(u.text)
        for w in re.findall(r"[a-z][a-z'-]{2,}", u.text.lower()):
            w = w.strip("'-")
            if w not in STOPWORDS and len(w) > 2 and not w.endswith("'s"):
                words[w] += 1
    out: list[str] = []
    for w, _ in words.most_common():
        if w in names or any(w[:5] == k[:5] for k in out):
            continue  # skip names and near-duplicates (cancel / cancelling)
        out.append(w)
        if len(out) == n:
            break
    return out


def _describe(value: float) -> str:
    if value >= 0.35:
        return "positive"
    if value >= 0.05:
        return "slightly positive"
    if value > -0.05:
        return "neutral"
    if value > -0.35:
        return "slightly negative"
    return "negative"


def outcome_for(moments: list[Moment]) -> str:
    types = {m.type for m in moments}
    if "resolution" in types:
        return "resolved"
    if "escalation_request" in types:
        return "escalated"
    return "unresolved"


def summarise(
    utts: list[Utterance], start: float, end: float, moments: list[Moment], outcome: str
) -> str:
    labelled = any(u.speaker == "customer" for u in utts)
    customer = [u for u in utts if u.speaker == "customer"]
    issue = next(
        (u.text for u in customer if len(u.text.split()) >= 6), customer[0].text if customer else ""
    )
    if len(issue) > 180:
        issue = issue[:177].rsplit(" ", 1)[0] + "..."
    parts = []
    if issue:
        parts.append(f"Customer's issue: \u201c{issue}\u201d")
    if not labelled:
        parts.append("Speakers aren't labelled, so sentiment covers the whole conversation.")
        parts.append(
            f"Sentiment moved from {_describe(start)} ({start:+.2f}) to {_describe(end)} ({end:+.2f})."
        )
    else:
        parts.append(
            f"Customer sentiment moved from {_describe(start)} ({start:+.2f}) to {_describe(end)} ({end:+.2f})."
        )
    parts.append(f"Outcome: {outcome}.")
    flagged = Counter(m.type for m in moments if MOMENT_INFO[m.type][0] in ("critical", "warning"))
    if flagged:
        listed = ", ".join(
            f"{MOMENT_INFO[t][1].lower()}{f' (x{c})' if c > 1 else ''}" for t, c in flagged.items()
        )
        parts.append(f"Flags: {listed}.")
    return " ".join(parts)
