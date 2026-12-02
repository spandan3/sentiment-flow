import io

from app.analysis.transcript import ParsedTranscript, Utterance
from app.services import pipeline, transcription

TRANSCRIPT = (
    "[00:00] Agent: Hello, thanks for calling Acme.\n"
    "[00:03] Customer: I was overcharged and I'm really frustrated.\n"
    "[00:09] Agent: I'm so sorry about that. I've refunded the charge.\n"
    "[00:15] Customer: Thank you, that's sorted then. I appreciate it.\n"
    "[00:20] Agent: Anything else? Have a great day.\n"
)


def test_health_and_config(client):
    assert client.get("/api/health").json() == {"status": "ok"}
    cfg = client.get("/api/config").json()
    assert cfg["storage"] == "local" and cfg["transcriber"] == "none"
    assert ".vtt" in cfg["transcript_extensions"]


def test_samples_are_seeded_and_listed(client):
    body = client.get("/api/calls").json()
    assert body["total"] == 5
    assert all(c["status"] == "analyzed" and c["is_sample"] for c in body["items"])
    billing = next(c for c in body["items"] if "Billing" in c["title"])
    assert billing["flags"] == ["churn_risk", "escalation_request"]


def test_stats(client):
    s = client.get("/api/stats").json()
    assert s["total_calls"] == s["analyzed"] == 5
    assert s["flagged_calls"] == 2
    assert s["outcome_counts"]["escalated"] == 1
    assert 0 < s["avg_qa_score"] < 100


def test_search_and_filter(client):
    assert client.get("/api/calls", params={"q": "billing"}).json()["total"] == 1
    assert client.get("/api/calls", params={"status": "failed"}).json()["total"] == 0


def test_upload_transcript_file_is_analysed(empty_client):
    r = empty_client.post(
        "/api/calls",
        files={"file": ("refund_call.txt", io.BytesIO(TRANSCRIPT.encode()), "text/plain")},
    )
    assert r.status_code == 202
    created = r.json()
    assert created["title"] == "refund call" and created["status"] == "queued"
    call = empty_client.get(f"/api/calls/{created['id']}").json()
    assert call["status"] == "analyzed"
    assert call["outcome"] == "resolved"
    assert len(call["segments"]) == 5
    assert {"empathy", "resolution"} <= {m["type"] for m in call["moments"]}
    assert call["qa_score"] > 80
    assert call["has_media"] is False
    file = empty_client.get(f"/api/calls/{created['id']}/file")
    assert file.status_code == 200 and file.text == TRANSCRIPT


def test_paste_transcript(empty_client):
    r = empty_client.post("/api/calls/text", json={"title": "Pasted", "transcript": TRANSCRIPT})
    assert r.status_code == 202
    assert empty_client.get(f"/api/calls/{r.json()['id']}").json()["status"] == "analyzed"


def test_unparseable_transcript_marks_call_failed(empty_client):
    r = empty_client.post("/api/calls/text", json={"transcript": "# just a comment"})
    call = empty_client.get(f"/api/calls/{r.json()['id']}").json()
    assert call["status"] == "failed" and "empty" in call["error"]


def test_rejects_bad_uploads(empty_client, monkeypatch):
    r = empty_client.post("/api/calls", files={"file": ("x.pdf", b"%PDF", "application/pdf")})
    assert r.status_code == 415
    r = empty_client.post("/api/calls", files={"file": ("x.txt", b"   ", "text/plain")})
    assert r.status_code == 400
    r = empty_client.post("/api/calls", files={"file": ("call.mp3", b"ID3", "audio/mpeg")})
    assert r.status_code == 400 and "transcription is off" in r.json()["detail"]
    monkeypatch.setenv("MAX_UPLOAD_MB", "1")
    from app.config import get_settings

    get_settings.cache_clear()
    big = b"Agent: hi\n" * 120_000
    r = empty_client.post("/api/calls", files={"file": ("big.txt", big, "text/plain")})
    assert r.status_code == 413
    assert empty_client.get("/api/calls").json()["total"] == 0


def test_audio_upload_uses_transcriber(empty_client, monkeypatch):
    monkeypatch.setattr(
        transcription,
        "resolve_backend",
        lambda: transcription.TranscriberInfo("faster-whisper", "fake"),
    )
    import app.api.calls as calls_api

    monkeypatch.setattr(calls_api, "resolve_backend", transcription.resolve_backend)

    def fake_transcribe(data, filename):
        assert data == b"RIFF-fake-audio" and filename == "call.wav"
        utts = [
            Utterance("unknown", "Hello, thanks for calling.", 0, 2),
            Utterance("unknown", "My order never arrived and I'm upset.", 2.5, 6),
            Utterance("unknown", "I'm sorry. I've refunded it and it's resolved.", 6.5, 10),
        ]
        return ParsedTranscript(utts, timing_estimated=False), "en"

    monkeypatch.setattr(pipeline, "transcribe", fake_transcribe)
    r = empty_client.post(
        "/api/calls", files={"file": ("call.wav", b"RIFF-fake-audio", "audio/wav")}
    )
    assert r.status_code == 202
    call = empty_client.get(f"/api/calls/{r.json()['id']}").json()
    assert call["status"] == "analyzed" and call["language"] == "en"
    assert call["source"] == "audio" and call["has_media"] is True
    assert {c["key"] for c in call["qa_breakdown"] if not c["applicable"]} == {
        "greeting",
        "empathy",
        "talk_balance",
        "closing",
    }
    media = empty_client.get(f"/api/calls/{call['id']}/file")
    assert media.status_code == 200 and media.content == b"RIFF-fake-audio"
    assert media.headers["content-type"] == "audio/wav"


def test_reanalyze_and_delete(client, settings_env):
    call = client.get("/api/calls").json()["items"][0]
    r = client.post(f"/api/calls/{call['id']}/reanalyze")
    assert r.status_code == 202
    assert client.get(f"/api/calls/{call['id']}").json()["status"] == "analyzed"
    uploads = settings_env / "uploads"
    before = len(list(uploads.iterdir()))
    assert client.delete(f"/api/calls/{call['id']}").status_code == 204
    assert client.get(f"/api/calls/{call['id']}").status_code == 404
    assert len(list(uploads.iterdir())) == before - 1


def test_reload_samples_restores_them(client):
    ids = [c["id"] for c in client.get("/api/calls").json()["items"]]
    for i in ids[:3]:
        client.delete(f"/api/calls/{i}")
    client.post("/api/calls/text", json={"transcript": TRANSCRIPT})
    body = client.post("/api/calls/samples").json()
    assert body["total"] == 6
    assert sum(c["is_sample"] for c in body["items"]) == 5


def test_unknown_call_is_404(client):
    assert client.get("/api/calls/nope").status_code == 404
    assert client.post("/api/calls/nope/reanalyze").status_code == 404


def test_openai_transcriber_parses_segments(settings_env, monkeypatch):
    monkeypatch.setenv("TRANSCRIBER", "openai")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    from app.config import get_settings

    get_settings.cache_clear()
    assert transcription.resolve_backend().backend == "openai"
    seen = {}

    class FakeResponse:
        status_code = 200

        def json(self):
            return {
                "language": "english",
                "segments": [
                    {"start": 0.0, "end": 2.0, "text": " Hello, thanks for calling."},
                    {"start": 2.5, "end": 5.0, "text": " "},
                    {"start": 5.5, "end": 8.0, "text": " My order is late."},
                ],
            }

    def fake_post(url, headers, data, files, timeout):
        seen.update(url=url, auth=headers["Authorization"], model=data["model"])
        return FakeResponse()

    monkeypatch.setattr(transcription.httpx, "post", fake_post)
    parsed, lang = transcription.transcribe(b"audio", "call.mp3")
    assert seen == {
        "url": "https://api.openai.com/v1/audio/transcriptions",
        "auth": "Bearer sk-test",
        "model": "whisper-1",
    }
    assert lang == "english"
    assert [(u.speaker, u.text, u.start) for u in parsed.utterances] == [
        ("unknown", "Hello, thanks for calling.", 0.0),
        ("unknown", "My order is late.", 5.5),
    ]


def test_transcriber_misconfiguration_is_reported(settings_env, monkeypatch):
    from app.config import get_settings

    monkeypatch.setenv("TRANSCRIBER", "openai")
    get_settings.cache_clear()
    info = transcription.resolve_backend()
    assert info.backend == "none" and "OPENAI_API_KEY" in info.detail
