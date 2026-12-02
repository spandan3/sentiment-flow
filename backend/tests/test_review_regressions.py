"""Regression tests for issues found in review."""

import pytest

from app.analysis import analyze, parse_transcript
from app.analysis.moments import CHURN, ESCALATION, RESOLUTION, _affirmed
from app.services.pipeline import decode_text


@pytest.mark.parametrize(
    ("pattern", "text", "expected"),
    [
        (ESCALATION, "Then I want to speak to a supervisor.", True),
        (ESCALATION, "Please escalate this now.", True),
        (ESCALATION, "I can escalate this to my supervisor if needed.", False),
        (ESCALATION, "No need to escalate, I just have a question.", False),
        (CHURN, "I'm cancelling my service and switching to another provider.", True),
        (CHURN, "I'd like to cancel my subscription please.", True),
        (CHURN, "I can't cancel my order online.", False),
        (CHURN, "I'm leaving for vacation next week.", False),
        (CHURN, "I have a question about switching to paperless billing.", False),
        (RESOLUTION, "Yes, it's working now.", True),
        (RESOLUTION, "I've also waived the shipping fee.", True),
        (RESOLUTION, "It was working fine yesterday though.", False),
        (RESOLUTION, "Is it fixed now?", False),
        (RESOLUTION, "It's not fixed.", False),
    ],
)
def test_moment_patterns(pattern, text, expected):
    assert _affirmed(pattern, text, allow_questions=pattern is not RESOLUTION) is expected


def test_question_and_past_tense_do_not_count_as_resolution():
    r = analyze(
        parse_transcript(
            "Agent: Hello, thanks for calling.\n"
            "Customer: My internet stopped. It was working fine yesterday though.\n"
            "Agent: Let me check. Is it fixed now?\n"
            "Customer: No, still nothing.\n"
        )
    )
    assert r.outcome == "unresolved"
    assert {c["key"]: c["points"] for c in r.qa_breakdown}["resolution"] == 0


def test_unlabelled_summary_does_not_quote_an_agent_line_as_the_issue():
    r = analyze(parse_transcript("Thanks for calling, how can I help you today?\n"))
    assert "Customer's issue" not in r.summary
    assert "Speakers aren't labelled" in r.summary


@pytest.mark.parametrize(
    ("text", "speakers"),
    [
        ("Priya (Agent): Hello.\nSam (Customer): Hi, my bill is wrong.", ["agent", "customer"]),
        ("Agent - Hello.\nCustomer - Hi, my bill is wrong.", ["agent", "customer"]),
    ],
)
def test_more_speaker_label_styles(text, speakers):
    assert [u.speaker for u in parse_transcript(text).utterances] == speakers


def test_bare_time_in_a_continuation_line_is_text():
    utts = parse_transcript(
        "[00:00] Agent: When suits you?\n[00:03] Customer: Tomorrow.\n2:30 works"
    ).utterances
    assert utts[-1].text == "Tomorrow. 2:30 works" and utts[-1].start == 3


def test_invalid_timestamp_and_hash_lines():
    utts = parse_transcript("[99:99] Agent: hi\n#1 priority is speed\n# a comment").utterances
    assert [(u.speaker, u.text, u.start) for u in utts] == [
        ("agent", "hi #1 priority is speed", 0.0)
    ]


def test_multi_voice_vtt_cue_is_split():
    vtt = (
        "WEBVTT\n\n00:00:00.000 --> 00:00:04.000\n<v Agent>Hello there.<v Customer>Hi, it broke.\n"
    )
    utts = parse_transcript(vtt).utterances
    assert [(u.speaker, u.text) for u in utts] == [
        ("agent", "Hello there."),
        ("customer", "Hi, it broke."),
    ]
    # split by word count: 2 words vs 3 words over 4 seconds
    assert utts[0].end == pytest.approx(1.6) and utts[1].end == pytest.approx(4.0)


def test_decode_text_handles_cp1252_and_rejects_binary():
    assert "café" in decode_text("Agent: Hi.\nCustomer: café x\n".encode("cp1252"))
    assert decode_text("Agent: hi".encode("utf-16")) == "Agent: hi"
    with pytest.raises(ValueError):
        decode_text(bytes(range(256)) * 4)


def test_timestamps_are_utc(client):
    item = client.get("/api/calls").json()["items"][0]
    assert item["created_at"].endswith(("Z", "+00:00"))


def test_interrupted_calls_are_failed_on_startup(settings_env, monkeypatch):
    from fastapi.testclient import TestClient

    from app.db import get_sessionmaker
    from app.main import create_app
    from app.models import Call

    with TestClient(create_app()) as c:
        call_id = c.get("/api/calls").json()["items"][0]["id"]
    with get_sessionmaker()() as db:
        db.get(Call, call_id).status = "processing"
        db.commit()
    with TestClient(create_app()) as c:
        call = c.get(f"/api/calls/{call_id}").json()
        assert call["status"] == "failed" and "restart" in call["error"]
        assert c.get("/api/stats").json()["pending"] == 0
        assert c.post(f"/api/calls/{call_id}/reanalyze").status_code == 202


def test_deleting_during_analysis_is_harmless(empty_client):
    from app.services import pipeline

    r = empty_client.post("/api/calls/text", json={"transcript": "Agent: hi\nCustomer: hello"})
    call_id = r.json()["id"]
    assert empty_client.delete(f"/api/calls/{call_id}").status_code == 204
    pipeline.process_call(call_id)  # must not raise


def test_unknown_api_path_is_404_in_one_process_mode(settings_env, monkeypatch):
    from fastapi.testclient import TestClient

    from app.config import get_settings
    from app.main import create_app

    dist = settings_env / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<html>app</html>")
    monkeypatch.setenv("FRONTEND_DIST", str(dist))
    get_settings.cache_clear()
    with TestClient(create_app()) as c:
        assert c.get("/api/nope").status_code == 404
        assert c.get("/calls/123").text == "<html>app</html>"
