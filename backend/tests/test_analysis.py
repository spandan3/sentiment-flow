from pathlib import Path

import pytest

from app.analysis import analyze, parse_transcript
from app.analysis.evaluate import evaluate
from app.analysis.sentiment import label, score
from app.analysis.transcript import ParsedTranscript, Utterance

SAMPLES = Path(__file__).resolve().parents[1] / "samples"


def run(name: str):
    return analyze(parse_transcript((SAMPLES / name).read_text()))


def types(result) -> set[str]:
    return {m["type"] for m in result.moments}


def test_domain_lexicon_catches_support_vocabulary():
    assert score("I was overcharged on my bill.", domain=False) == 0
    assert label(score("I was overcharged on my bill.")) == "negative"
    assert label(score("Great, that fixed it, thank you!")) == "positive"
    assert label(score("My postcode is M5V 2T6.")) == "neutral"


def test_sentiment_evaluation_does_not_regress():
    stock, tuned = evaluate(domain=False), evaluate(domain=True)
    assert tuned["n"] == 120
    assert tuned["accuracy"] >= 0.80
    assert tuned["macro_f1"] > stock["macro_f1"]


def test_resolved_outage_call_scores_well():
    r = run("01-internet-outage-resolved.txt")
    assert r.outcome == "resolved"
    assert r.qa_grade == "Excellent"
    assert {"empathy", "resolution", "recovery"} <= types(r)
    assert "escalation_request" not in types(r)
    assert r.start_sentiment < 0 < r.end_sentiment
    assert all(c["applicable"] for c in r.qa_breakdown)


def test_escalated_billing_call_scores_poorly():
    r = run("02-billing-dispute-escalated.txt")
    assert r.outcome == "escalated"
    assert r.qa_score < 30
    assert {"escalation_request", "churn_risk", "negative_spike"} <= types(r)
    crit = {c["key"]: c for c in r.qa_breakdown}
    assert crit["empathy"]["points"] == 0
    assert crit["greeting"]["points"] == 0
    assert "Flags:" in r.summary


def test_retention_call_flags_churn_but_resolves():
    r = run("03-cancellation-retained.txt")
    assert "churn_risk" in types(r) and r.outcome == "resolved"
    assert {c["key"]: c["points"] for c in r.qa_breakdown}["escalation"] == 5


def test_samples_are_ranked_sensibly():
    scores = {p.name: analyze(parse_transcript(p.read_text())).qa_score for p in SAMPLES.iterdir()}
    assert max(scores, key=scores.get).startswith("01")
    assert min(scores, key=scores.get).startswith("02")


def test_keywords_skip_names_and_duplicates():
    r = run("03-cancellation-retained.txt")
    assert "jordan" not in r.keywords
    assert not ({"cancel", "cancelling"} <= set(r.keywords))


def test_segments_and_trend_shape():
    r = run("05-app-login-bug.vtt")
    assert [s["idx"] for s in r.segments] == list(range(len(r.segments)))
    assert all(-1 <= s["sentiment"] <= 1 for s in r.segments)
    assert r.segments[0]["trend"] == 0.0  # agent spoke first, no customer turns yet
    assert r.duration_sec == pytest.approx(94.0)
    assert "long_silence" in types(r)


def test_unlabelled_audio_skips_speaker_criteria():
    parsed = ParsedTranscript(
        [
            Utterance("unknown", "Hello, thanks for calling.", 0, 2),
            Utterance("unknown", "My bill is wrong and this is unacceptable.", 2.5, 5),
            Utterance("unknown", "I'm sorry, I've refunded the charge.", 5.5, 8),
            Utterance("unknown", "Thank you, that's fixed then.", 8.5, 10),
        ],
        timing_estimated=False,
    )
    r = analyze(parsed)
    crit = {c["key"]: c for c in r.qa_breakdown}
    assert not crit["greeting"]["applicable"] and crit["greeting"]["points"] is None
    assert crit["resolution"]["applicable"]
    assert 0 <= r.qa_score <= 100
    assert "empathy" in types(r)


def test_estimated_timing_never_reports_silence():
    r = analyze(parse_transcript("Agent: Hi.\nCustomer: " + "word " * 200 + "\nAgent: Okay."))
    assert "long_silence" not in types(r)
