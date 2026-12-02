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


# Escalation and churn patterns are phrased as requests or intentions, so an agent
# saying "I can escalate this" or a customer saying "I can't cancel my order online"
# is not flagged. Matches are also skipped when negated (see _affirmed).
ESCALATION = _rx(
    r"(?:speak|talk)\s+(?:to|with)\s+(?:a|your|the)\s+(?:supervisor|manager|someone (?:else|senior|in charge))",
    r"(?:get|give|put)\s+me\s+(?:through\s+to\s+)?(?:a|your|the)\s+(?:supervisor|manager)",
    r"(?:want|need|like|demand)\s+(?:you\s+)?to\s+escalate",
    r"escalate\s+(?:this|it|my\s+(?:case|complaint|issue))\s+(?:now|please|immediately|right\s+now)",
    r"(?:file|make|lodge|raise)\s+a\s+(?:formal\s+)?complaint",
)
CHURN = _rx(
    r"cancel+(?:ing|ed)?\s+(?:my|our|the)\s+(?:service|subscription|plan|account|contract|membership|internet|line)",
    r"close\s+(?:my|our)\s+account",
    r"switch(?:ing)?\s+to\s+(?:another|a\s+different|a\s+new|a\s+competitor|your\s+competitor)",
    r"switch(?:ing)?\s+(?:providers|carriers|companies|banks)",
    r"take\s+my\s+business\s+elsewhere",
    r"going\s+(?:with|to)\s+(?:a\s+)?competitor",
    r"done\s+with\s+(?:you|this\s+company|your\s+company)",
    r"(?:leave|leaving)\s+(?:you|your\s+company)\b(?!\s+(?:a|on)\b)",
    r"port(?:ing)?\s+my\s+number",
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
    r"(?:that|it|this)(?:'s|\s+is|\s+has\s+been|\s+has)?\s+(?:all\s+)?(?:fixed|resolved|sorted)",
    r"(?:that|it)(?:'s|\s+is)?\s+working\s+(?:now|again)",
    r"(?:issue|problem)\s+(?:is|has\s+been)\s+(?:resolved|fixed)",
    r"you'?re\s+all\s+set",
    r"(?:refund|credit)\s+(?:has\s+been|was|is)\s+(?:processed|applied|issued)",
    r"i'?ve\s+(?:also\s+|just\s+|now\s+)?(?:applied|issued|processed|credited|refunded|waived|reversed)",
    r"(?:it'?s|its)\s+(?:back|up)\s+(?:on|now)",
    r"(?:that|this)\s+(?:solves|fixes)\s+it",
)

NEGATION = re.compile(
    r"\b(?:not|no|never|don'?t|doesn'?t|didn'?t|isn'?t|wasn'?t|won'?t|can'?t|cannot|no need to|without)\W+(?:\w+\W+){0,2}$",
    re.IGNORECASE,
)


def _affirmed(pattern: re.Pattern, text: str, allow_questions: bool = True) -> bool:
    """True if ``pattern`` matches in a sentence that isn't negated (or, optionally, a question)."""
    for sentence in re.split(r"(?<=[.!?])\s+", text):
        if not allow_questions and sentence.rstrip().endswith("?"):
            continue
        for m in pattern.finditer(sentence):
            if not NEGATION.search(sentence[: m.start()]):
                return True
    return False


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
        if is_customer and _affirmed(ESCALATION, u.text):
            add("escalation_request", i, "Asked for a supervisor or to escalate")
        if is_customer and _affirmed(CHURN, u.text):
            add("churn_risk", i, "Mentioned cancelling or switching provider")
        if is_agent and EMPATHY.search(u.text):
            add("empathy", i, "Acknowledged the customer's situation")
        if is_agent and HOLD.search(u.text):
            add("hold_or_transfer", i, "Put the customer on hold or transferred them")
        if i >= len(utts) * 0.3 and _affirmed(RESOLUTION, u.text, allow_questions=False):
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
