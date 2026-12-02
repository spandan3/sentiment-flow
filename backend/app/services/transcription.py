"""Speech-to-text for audio uploads.

Two backends, chosen with ``TRANSCRIBER``:

* ``faster-whisper``: runs Whisper locally on CPU (``pip install faster-whisper``).
  The model is downloaded from Hugging Face the first time it is used.
* ``openai``: any OpenAI-compatible ``/audio/transcriptions`` endpoint
  (``OPENAI_API_KEY``, optional ``OPENAI_BASE_URL``).

``auto`` (the default) picks faster-whisper when it is installed, then the
OpenAI-compatible API when ``OPENAI_API_KEY`` is set, and otherwise reports that
audio is unavailable. Transcript uploads never need either.
Neither backend separates speakers, so audio calls are analysed with speaker
labels marked unknown and the speaker-dependent QA criteria are skipped.
"""

from __future__ import annotations

import importlib.util
import tempfile
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import httpx

from ..analysis.transcript import ParsedTranscript, Utterance
from ..config import get_settings


class TranscriptionUnavailable(RuntimeError):
    pass


@dataclass
class TranscriberInfo:
    backend: str  # faster-whisper | openai | none
    detail: str


def resolve_backend() -> TranscriberInfo:
    s = get_settings()
    choice = s.transcriber.strip().lower()
    has_fw = importlib.util.find_spec("faster_whisper") is not None
    if choice == "auto":
        if has_fw:
            choice = "faster-whisper"
        elif s.openai_api_key:
            choice = "openai"
        else:
            choice = "none"
    if choice == "faster-whisper":
        if not has_fw:
            return TranscriberInfo(
                "none", "TRANSCRIBER=faster-whisper but the package is not installed"
            )
        return TranscriberInfo(
            "faster-whisper", f"Whisper '{s.whisper_model}' on {s.whisper_device}"
        )
    if choice == "openai":
        if not s.openai_api_key:
            return TranscriberInfo("none", "TRANSCRIBER=openai but OPENAI_API_KEY is not set")
        return TranscriberInfo("openai", f"{s.openai_transcribe_model} via {s.openai_base_url}")
    return TranscriberInfo(
        "none",
        "Audio transcription is off. Install faster-whisper or set OPENAI_API_KEY; "
        "transcript uploads work without either.",
    )


def transcribe(data: bytes, filename: str) -> tuple[ParsedTranscript, str | None]:
    """Return utterances and the detected language."""
    info = resolve_backend()
    if info.backend == "faster-whisper":
        return _faster_whisper(data, filename)
    if info.backend == "openai":
        return _openai(data, filename)
    raise TranscriptionUnavailable(info.detail)


@lru_cache
def _whisper_model():
    from faster_whisper import WhisperModel

    s = get_settings()
    return WhisperModel(
        s.whisper_model, device=s.whisper_device, compute_type=s.whisper_compute_type
    )


def _to_parsed(raw_segments: list[tuple[float, float, str]]) -> ParsedTranscript:
    utts = [
        Utterance("unknown", t.strip(), float(a), float(b)) for a, b, t in raw_segments if t.strip()
    ]
    if not utts:
        raise ValueError("No speech was detected in the recording.")
    return ParsedTranscript(utterances=utts, timing_estimated=False)


def _faster_whisper(data: bytes, filename: str) -> tuple[ParsedTranscript, str | None]:
    with tempfile.NamedTemporaryFile(suffix=Path(filename).suffix) as tmp:
        tmp.write(data)
        tmp.flush()
        segments, info = _whisper_model().transcribe(tmp.name, vad_filter=True)
        raw = [(seg.start, seg.end, seg.text) for seg in segments]
    return _to_parsed(raw), getattr(info, "language", None)


def _openai(data: bytes, filename: str) -> tuple[ParsedTranscript, str | None]:
    s = get_settings()
    resp = httpx.post(
        f"{s.openai_base_url.rstrip('/')}/audio/transcriptions",
        headers={"Authorization": f"Bearer {s.openai_api_key}"},
        data={"model": s.openai_transcribe_model, "response_format": "verbose_json"},
        files={"file": (filename, data)},
        timeout=300,
    )
    if resp.status_code >= 400:
        raise RuntimeError(f"Transcription API returned {resp.status_code}: {resp.text[:200]}")
    body = resp.json()
    segs = body.get("segments") or [
        {"start": 0.0, "end": body.get("duration") or 0.0, "text": body.get("text", "")}
    ]
    return _to_parsed([(x["start"], x["end"], x["text"]) for x in segs]), body.get("language")
