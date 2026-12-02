"""Flag the moments a QA reviewer would want to jump to."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass

from .transcript import Utterance


@dataclass
class Moment:
    type: str
    severity: str  # critical | warning | positive | info
    segment: int
    time: float
    speaker: str
    text: str
    detail: str

    def to_dict(self) -> dict:
        return asdict(self)


MOMENT_INFO: dict[str, tuple[str, str]] = {
    # type: (severity, label)
    "escalation_request": ("critical", "Customer asked to escalate"),
    "churn_risk": ("critical", "Churn risk"),
    "negative_spike": ("warning", "Sentiment drop"),
    "long_silence": ("warning", "Long silence"),
    "hold_or_transfer": ("info", "Hold / transfer"),
    "empathy": ("positive", "Agent empathy"),
    "recovery": ("positive", "Sentiment recovery"),
    "resolution": ("positive", "Resolution confirmed"),
}


def _rx(*phrases: str) -> re.Pattern:
    return re.compile(r"\b(?:" + "|".join(phrases) + r")\b", re.IGNORECASE)


ESCALATION = _rx(
    r"(?:speak|talk)\s+(?:to|with)\s+(?:a|your|the)\s+(?:supervisor|manager|someone else)",
    r"escalate",
    r"supervisor",
    r"file a complaint",
    r"formal complaint",
)
CHURN = _rx(
    r"cancel+(?:ing|ed)?\s+(?:my|the|our)",
    r"close my account",
    r"switch(?:ing)?\s+(?:to|provider|providers|carriers?)",
    r"take my business",
    r"going (?:with|to) (?:a )?competitor",
    r"done with (?:you|this company)",
    r"(?:leave|leaving) (?:you|for)",
    r"port(?:ing)? my number",
)
EMPATHY = _rx(
    r"i(?:'m| am) (?:so |really |very )?sorry",
    r"i apologi[sz]e",
    r"my apologies",
    r"i (?:completely |totally |really )?understand",
    r"that must (?:be|have been)",
    r"i can (?:see|imagine|hear) (?:how|why|that)",
    r"that'?s frustrating",
    r"thank you for (?:your )?(?:patience|bearing with)",
)
HOLD = _rx(
    r"(?:put|place) you on (?:a (?:brief|quick|short) )?hold",
    r"transfer(?:ring)? you",
    r"bear with me",
    r"one moment while",
)
RESOLUTION = _rx(
    r"(?:that|it|this)(?:'s| is| has been| has| was)? (?:all )?(?:fixed|resolved|sorted|working)",
    r"(?:that|it)(?:'s| is)? working (?:now|again)",
    r"(?:issue|problem) (?:is|has been) (?:resolved|fixed)",
    r"you'?re all set",
    r"all set",
    r"(?:refund|credit) (?:has been|was|is) (?:processed|applied|issued)",
    r"i'?ve (?:also |just |now )?(?:applied|issued|processed|credited|refunded|waived|reversed)",
    r"(?:it'?s|its) (?:back|up) (?:on|now)",
    r"(?:that|this) (?:solves|fixes) it",
)

NEGATIVE_SPIKE = -0.6
DROP = 0.8
SILENCE_SEC = 8.0


def detect_moments(
    utts: list[Utterance], scores: list[float], timing_estimated: bool
) -> list[Moment]:
    found: list[Moment] = []

    def add(kind: str, i: int, detail: str) -> None:
        u = utts[i]
        text = u.text if len(u.text) <= 220 else u.text[:217].rstrip() + "..."
        found.append(
            Moment(kind, MOMENT_INFO[kind][0], i, round(u.start or 0.0, 2), u.speaker, text, detail)
        )

    customer_hist: list[float] = []
    was_negative = False
    recovered = False
    for i, (u, s) in enumerate(zip(utts, scores, strict=True)):
        is_customer = u.speaker in ("customer", "unknown")
        is_agent = u.speaker in ("agent", "unknown")
        if is_customer and ESCALATION.search(u.text):
            add("escalation_request", i, "Asked for a supervisor or to escalate")
        if is_customer and CHURN.search(u.text):
            add("churn_risk", i, "Mentioned cancelling or switching provider")
        if is_agent and EMPATHY.search(u.text):
            add("empathy", i, "Acknowledged the customer's situation")
        if is_agent and HOLD.search(u.text):
            add("hold_or_transfer", i, "Put the customer on hold or transferred them")
        if RESOLUTION.search(u.text) and i >= len(utts) * 0.3:
            add("resolution", i, "Fix or outcome confirmed on the call")

        if u.speaker == "customer" or (u.speaker == "unknown"):
            baseline = sum(customer_hist[-3:]) / len(customer_hist[-3:]) if customer_hist else 0.0
            if s <= NEGATIVE_SPIKE or (customer_hist and baseline - s >= DROP):
                add("negative_spike", i, f"Sentiment {s:+.2f} (recent average {baseline:+.2f})")
            if s <= -0.3:
                was_negative = True
            elif was_negative and not recovered and s >= 0.3:
                recovered = True
                add("recovery", i, f"First clearly positive turn after negativity ({s:+.2f})")
            customer_hist.append(s)

        if not timing_estimated and i > 0:
            gap = (u.start or 0) - (utts[i - 1].end or 0)
            if gap >= SILENCE_SEC:
                add("long_silence", i, f"{gap:.0f}s of silence before this turn")

    # Keep one flag per (type, segment) and, for noisy types, the first few only.
    unique: dict[tuple[str, int], Moment] = {}
    for m in found:
        unique.setdefault((m.type, m.segment), m)
    counts: dict[str, int] = {}
    out = []
    for m in sorted(unique.values(), key=lambda m: (m.segment, m.type)):
        counts[m.type] = counts.get(m.type, 0) + 1
        if m.type in ("empathy", "resolution", "hold_or_transfer") and counts[m.type] > 2:
            continue
        out.append(m)
    return out
