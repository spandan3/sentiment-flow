"""A transparent, rule-based QA scorecard (0-100).

Every criterion reports the evidence behind its points, so a reviewer can see
exactly why a call scored the way it did. Criteria that need speaker labels are
marked not applicable when the transcript has none (e.g. raw audio without
diarization), and the score is rescaled over the criteria that remain.
"""

from __future__ import annotations

import re

from .moments import Moment
from .transcript import Utterance

GREETING = re.compile(
    r"\b(?:hi|hello|hey|good (?:morning|afternoon|evening)|thanks? (?:you )?for (?:calling|contacting|reaching)|welcome to)\b",
    re.IGNORECASE,
)
CLOSING = re.compile(
    r"\b(?:anything else|have a (?:great|good|nice|lovely) (?:day|evening|one|night)|thanks? (?:you )?for (?:calling|your patience|being)|take care)\b",
    re.IGNORECASE,
)

GRADES = [(85, "Excellent"), (70, "Good"), (50, "Needs work"), (0, "Poor")]


def grade_for(score: float) -> str:
    return next(g for cutoff, g in GRADES if score >= cutoff)


def _criterion(
    key: str, label: str, max_points: float, points: float | None, evidence: str
) -> dict:
    return {
        "key": key,
        "label": label,
        "max_points": max_points,
        "points": None if points is None else round(points, 1),
        "applicable": points is not None,
        "evidence": evidence,
    }


def _quote(text: str, limit: int = 90) -> str:
    if len(text) <= limit:
        return f'"{text}"'
    return '"' + text[:limit].rsplit(" ", 1)[0].rstrip(",.;:") + '..."'


def _avg(values: list[float]) -> float:
    return sum(values) / len(values) if values else 0.0


def customer_arc(utts: list[Utterance], scores: list[float]) -> tuple[float, float]:
    cust = [s for u, s in zip(utts, scores, strict=True) if u.speaker == "customer"]
    if not cust:
        cust = scores
    k = max(1, min(3, len(cust) // 3 or 1))
    return _avg(cust[:k]), _avg(cust[-k:])


def score_call(
    utts: list[Utterance], scores: list[float], moments: list[Moment]
) -> tuple[float, str, list[dict]]:
    has_roles = any(u.speaker == "agent" for u in utts) and any(
        u.speaker == "customer" for u in utts
    )
    types = {m.type for m in moments}
    agent = [u for u in utts if u.speaker == "agent"]
    crit: list[dict] = []

    # 1. Greeting (10)
    if has_roles:
        opener = next((u for u in agent[:2] if GREETING.search(u.text)), None)
        crit.append(
            _criterion(
                "greeting",
                "Professional greeting",
                10,
                10 if opener else 0,
                f"Agent opened with {_quote(opener.text)}"
                if opener
                else "No greeting in the agent's first two turns",
            )
        )
    else:
        crit.append(
            _criterion("greeting", "Professional greeting", 10, None, "Needs speaker labels")
        )

    # 2. Empathy (20)
    customer_negative = any(
        s <= -0.3 for u, s in zip(utts, scores, strict=True) if u.speaker in ("customer", "unknown")
    )
    if has_roles:
        n = sum(1 for m in moments if m.type == "empathy")
        if n:
            pts, ev = 20, f"{n} empathy statement{'s' if n > 1 else ''} from the agent"
        elif not customer_negative:
            pts, ev = 15, "No empathy statements, but the customer was never upset"
        else:
            pts, ev = 0, "Customer was upset and the agent never acknowledged it"
        crit.append(_criterion("empathy", "Empathy & acknowledgement", 20, pts, ev))
    else:
        crit.append(
            _criterion("empathy", "Empathy & acknowledgement", 20, None, "Needs speaker labels")
        )

    # 3. Resolution (25)
    res = [m for m in moments if m.type == "resolution"]
    if res:
        crit.append(
            _criterion(
                "resolution",
                "Issue resolved",
                25,
                25,
                f"Confirmed at {_mmss(res[-1].time)}: {_quote(res[-1].text)}",
            )
        )
    else:
        crit.append(
            _criterion(
                "resolution", "Issue resolved", 25, 0, "No confirmation that the issue was fixed"
            )
        )

    # 4. Customer sentiment trajectory (25)
    start, end = customer_arc(utts, scores)
    end_part = (end + 1) / 2
    lift_part = min(1.0, max(0.0, 0.5 + (end - start) / 2))
    pts = 25 * (0.6 * end_part + 0.4 * lift_part)
    crit.append(
        _criterion(
            "trajectory",
            "Customer sentiment trajectory",
            25,
            pts,
            f"Customer went from {start:+.2f} to {end:+.2f}",
        )
    )

    # 5. No escalation / churn (10)
    if "escalation_request" in types:
        crit.append(
            _criterion("escalation", "No escalation", 10, 0, "Customer asked for a supervisor")
        )
    elif "churn_risk" in types and not res:
        crit.append(
            _criterion(
                "escalation",
                "No escalation",
                10,
                0,
                "Customer threatened to leave and nothing was resolved",
            )
        )
    elif "churn_risk" in types:
        crit.append(
            _criterion("escalation", "No escalation", 10, 5, "Churn threat, later resolved")
        )
    else:
        crit.append(
            _criterion("escalation", "No escalation", 10, 10, "No escalation or churn threats")
        )

    # 6. Talk balance (5) and closing (5)
    if has_roles:
        agent_words = sum(len(u.text.split()) for u in agent)
        total = sum(len(u.text.split()) for u in utts) or 1
        share = agent_words / total
        pts = 5 if 0.35 <= share <= 0.70 else 2.5 if 0.25 <= share <= 0.80 else 0
        crit.append(
            _criterion(
                "talk_balance",
                "Balanced conversation",
                5,
                pts,
                f"Agent spoke {share:.0%} of the words",
            )
        )
        closer = next((u for u in reversed(agent[-2:]) if CLOSING.search(u.text)), None)
        crit.append(
            _criterion(
                "closing",
                "Courteous close",
                5,
                5 if closer else 0,
                f"Agent closed with {_quote(closer.text)}"
                if closer
                else "No closing courtesy in the agent's last turns",
            )
        )
    else:
        crit.append(
            _criterion("talk_balance", "Balanced conversation", 5, None, "Needs speaker labels")
        )
        crit.append(_criterion("closing", "Courteous close", 5, None, "Needs speaker labels"))

    applicable = [c for c in crit if c["applicable"]]
    possible = sum(c["max_points"] for c in applicable)
    total = round(100 * sum(c["points"] for c in applicable) / possible, 1) if possible else 0.0
    return total, grade_for(total), crit


def _mmss(sec: float) -> str:
    sec = int(round(sec))
    return f"{sec // 60}:{sec % 60:02d}"
