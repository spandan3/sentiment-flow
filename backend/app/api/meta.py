from collections import Counter

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import get_settings
from ..db import get_db
from ..models import Call
from ..schemas import AppConfig, Stats
from ..services.storage import get_storage
from ..services.transcription import resolve_backend
from .calls import AUDIO_EXT, FLAG_TYPES, TRANSCRIPT_EXT

router = APIRouter(tags=["meta"])


@router.get("/health")
def health():
    return {"status": "ok"}


@router.get("/config", response_model=AppConfig)
def config():
    info = resolve_backend()
    return AppConfig(
        storage=get_storage().kind,
        transcriber=info.backend,
        transcriber_detail=info.detail,
        max_upload_mb=get_settings().max_upload_mb,
        audio_extensions=sorted(AUDIO_EXT),
        transcript_extensions=sorted(TRANSCRIPT_EXT),
    )


@router.get("/stats", response_model=Stats)
def stats(db: Session = Depends(get_db)):
    calls = list(db.scalars(select(Call)))
    done = [c for c in calls if c.status == "analyzed"]
    moments = Counter(m["type"] for c in done for m in c.moments or [])
    outcomes = Counter(c.outcome for c in done if c.outcome)
    flagged = sum(1 for c in done if any(m["type"] in FLAG_TYPES for m in c.moments or []))

    def avg(values):
        values = [v for v in values if v is not None]
        return round(sum(values) / len(values), 3) if values else None

    return Stats(
        total_calls=len(calls),
        analyzed=len(done),
        pending=sum(1 for c in calls if c.status in ("queued", "processing")),
        failed=sum(1 for c in calls if c.status == "failed"),
        avg_qa_score=avg(c.qa_score for c in done),
        avg_sentiment=avg(c.avg_sentiment for c in done),
        resolution_rate=round(outcomes["resolved"] / len(done), 3) if done else None,
        flagged_calls=flagged,
        grade_counts=dict(Counter(c.qa_grade for c in done if c.qa_grade)),
        outcome_counts=dict(outcomes),
        moment_counts=dict(moments),
    )
