"""Run a stored call through transcription (for audio) and analysis."""

from __future__ import annotations

import logging

from sqlalchemy import delete
from sqlalchemy.orm import Session

from ..analysis import analyze, parse_transcript
from ..db import get_sessionmaker
from ..models import Call, Segment
from .storage import get_storage
from .transcription import transcribe

log = logging.getLogger(__name__)


def decode_text(data: bytes) -> str:
    for enc in ("utf-8-sig", "utf-16", "cp1252"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")


def analyse_call(db: Session, call: Call) -> None:
    """Analyse ``call`` in place. Raises on failure; the caller records it."""
    data = get_storage().read(call.storage_key)
    language = None
    if call.source == "audio":
        parsed, language = transcribe(data, call.original_filename or call.storage_key)
    else:
        parsed = parse_transcript(decode_text(data))
    result = analyze(parsed)

    db.execute(delete(Segment).where(Segment.call_id == call.id))
    db.add_all(Segment(call_id=call.id, **seg) for seg in result.segments)
    call.status = "analyzed"
    call.error = None
    call.language = language
    call.timing_estimated = parsed.timing_estimated
    call.duration_sec = result.duration_sec
    call.qa_score = result.qa_score
    call.qa_grade = result.qa_grade
    call.qa_breakdown = result.qa_breakdown
    call.moments = result.moments
    call.avg_sentiment = result.avg_sentiment
    call.start_sentiment = result.start_sentiment
    call.end_sentiment = result.end_sentiment
    call.outcome = result.outcome
    call.summary = result.summary
    call.keywords = result.keywords


def process_call(call_id: str) -> None:
    """Background task: analyse one call in its own session."""
    with get_sessionmaker()() as db:
        call = db.get(Call, call_id)
        if call is None:
            return
        call.status = "processing"
        db.commit()
        try:
            analyse_call(db, call)
        except Exception as exc:  # report every failure on the call itself
            db.rollback()
            call = db.get(Call, call_id)
            if call is None:
                return
            log.warning("analysis failed for %s: %s", call_id, exc)
            call.status = "failed"
            call.error = str(exc)[:500] or exc.__class__.__name__
        db.commit()
