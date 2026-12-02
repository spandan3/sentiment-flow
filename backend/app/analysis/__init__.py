"""Call analysis pipeline: utterances -> sentiment -> moments -> QA score -> summary."""

from __future__ import annotations

from dataclasses import dataclass, field

from .moments import detect_moments
from .qa import customer_arc, score_call
from .sentiment import label, score
from .summary import keywords, outcome_for, summarise
from .transcript import ParsedTranscript, Utterance, parse_transcript

__all__ = ["AnalysisResult", "analyze", "parse_transcript", "ParsedTranscript", "Utterance"]

TREND_WINDOW = 3


@dataclass
class AnalysisResult:
    segments: list[dict]
    moments: list[dict]
    qa_score: float
    qa_grade: str
    qa_breakdown: list[dict]
    avg_sentiment: float
    start_sentiment: float
    end_sentiment: float
    outcome: str
    summary: str
    keywords: list[str] = field(default_factory=list)
    duration_sec: float = 0.0


def _trend(utts: list[Utterance], scores: list[float]) -> list[float]:
    """Rolling mean of the customer's last few turns (the line on the chart)."""
    out, recent = [], []
    for u, s in zip(utts, scores, strict=True):
        if u.speaker != "agent":
            recent = (recent + [s])[-TREND_WINDOW:]
        out.append(round(sum(recent) / len(recent), 4) if recent else 0.0)
    return out


def analyze(parsed: ParsedTranscript) -> AnalysisResult:
    utts = parsed.utterances
    if not utts:
        raise ValueError("Nothing to analyse.")
    scores = [score(u.text) for u in utts]
    moments = detect_moments(utts, scores, parsed.timing_estimated)
    qa_score, qa_grade, breakdown = score_call(utts, scores, moments)
    start, end = customer_arc(utts, scores)
    cust = [s for u, s in zip(utts, scores, strict=True) if u.speaker != "agent"] or scores
    outcome = outcome_for(moments)
    trend = _trend(utts, scores)
    segments = [
        {
            "idx": i,
            "speaker": u.speaker,
            "start": round(u.start or 0.0, 2),
            "end": round(u.end or 0.0, 2),
            "text": u.text,
            "sentiment": s,
            "label": label(s),
            "trend": t,
        }
        for i, (u, s, t) in enumerate(zip(utts, scores, trend, strict=True))
    ]
    return AnalysisResult(
        segments=segments,
        moments=[m.to_dict() for m in moments],
        qa_score=qa_score,
        qa_grade=qa_grade,
        qa_breakdown=breakdown,
        avg_sentiment=round(sum(cust) / len(cust), 4),
        start_sentiment=round(start, 4),
        end_sentiment=round(end, 4),
        outcome=outcome,
        summary=summarise(utts, start, end, moments, outcome),
        keywords=keywords(utts),
        duration_sec=round(max(u.end or 0.0 for u in utts), 2),
    )
