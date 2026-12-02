from pathlib import Path

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    UploadFile,
)
from fastapi.responses import FileResponse, RedirectResponse, Response
from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import Session, selectinload

from ..config import get_settings
from ..db import get_db
from ..models import Call
from ..schemas import CallDetail, CallList, CallSummary, TextCallIn
from ..services.pipeline import process_call
from ..services.seed import seed_samples
from ..services.storage import get_storage, new_key
from ..services.transcription import resolve_backend

router = APIRouter(prefix="/calls", tags=["calls"])

AUDIO_EXT = {".wav", ".mp3", ".m4a", ".ogg", ".oga", ".webm", ".flac", ".mp4"}
TRANSCRIPT_EXT = {".txt", ".vtt", ".srt"}
FLAG_TYPES = ("escalation_request", "churn_risk")


def summary(call: Call) -> CallSummary:
    out = CallSummary.model_validate(call)
    out.flags = sorted({m["type"] for m in call.moments or [] if m["type"] in FLAG_TYPES})
    return out


def detail(call: Call) -> CallDetail:
    base = summary(call).model_dump()
    return CallDetail(
        **base,
        timing_estimated=call.timing_estimated,
        language=call.language,
        summary=call.summary,
        keywords=call.keywords,
        qa_breakdown=call.qa_breakdown,
        moments=call.moments,
        segments=call.segments,
        has_media=call.source == "audio",
    )


def get_call_or_404(db: Session, call_id: str) -> Call:
    call = db.get(Call, call_id, options=[selectinload(Call.segments)])
    if call is None:
        raise HTTPException(404, "Call not found")
    return call


@router.get("", response_model=CallList)
def list_calls(
    db: Session = Depends(get_db),
    status: str | None = None,
    q: str | None = Query(default=None, max_length=100),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
):
    stmt = select(Call)
    if status:
        stmt = stmt.where(Call.status == status)
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(or_(Call.title.ilike(like), Call.summary.ilike(like)))
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(stmt.order_by(Call.created_at.desc(), Call.title).limit(limit).offset(offset))
    return CallList(items=[summary(c) for c in rows], total=total)


async def _read_limited(file: UploadFile, limit_mb: int) -> bytes:
    limit = limit_mb * 1024 * 1024
    chunks, size = [], 0
    while chunk := await file.read(1024 * 1024):
        size += len(chunk)
        if size > limit:
            raise HTTPException(413, f"File is larger than {limit_mb} MB")
        chunks.append(chunk)
    return b"".join(chunks)


def _create(
    db: Session,
    tasks: BackgroundTasks,
    *,
    title: str,
    source: str,
    filename: str,
    data: bytes,
    content_type: str | None,
) -> Call:
    key = new_key(filename)
    get_storage().save(key, data, content_type)
    call = Call(
        title=title[:200],
        source=source,
        original_filename=filename[:255],
        storage_key=key,
        content_type=content_type,
    )
    db.add(call)
    db.commit()
    tasks.add_task(process_call, call.id)
    return call


@router.post("", response_model=CallSummary, status_code=202)
async def upload_call(
    tasks: BackgroundTasks,
    file: UploadFile = File(...),
    title: str | None = Form(default=None),
    db: Session = Depends(get_db),
):
    filename = Path(file.filename or "upload").name
    ext = Path(filename).suffix.lower()
    if ext in TRANSCRIPT_EXT:
        source = "transcript"
    elif ext in AUDIO_EXT:
        source = "audio"
        info = resolve_backend()
        if info.backend == "none":
            raise HTTPException(400, info.detail)
    else:
        allowed = ", ".join(sorted(TRANSCRIPT_EXT | AUDIO_EXT))
        raise HTTPException(
            415, f"Unsupported file type '{ext or filename}'. Use one of: {allowed}"
        )
    data = await _read_limited(file, get_settings().max_upload_mb)
    if not data.strip():
        raise HTTPException(400, "The file is empty")
    name = (title or "").strip() or Path(filename).stem.replace("_", " ").replace("-", " ")
    call = _create(
        db,
        tasks,
        title=name,
        source=source,
        filename=filename,
        data=data,
        content_type=file.content_type,
    )
    return summary(call)


@router.post("/text", response_model=CallSummary, status_code=202)
def create_from_text(body: TextCallIn, tasks: BackgroundTasks, db: Session = Depends(get_db)):
    if not body.transcript.strip():
        raise HTTPException(400, "The transcript is empty")
    title = (body.title or "").strip() or "Pasted transcript"
    call = _create(
        db,
        tasks,
        title=title,
        source="transcript",
        filename="pasted.txt",
        data=body.transcript.encode(),
        content_type="text/plain",
    )
    return summary(call)


@router.post("/samples", response_model=CallList)
def reload_samples(db: Session = Depends(get_db)):
    """Delete the sample calls and load fresh copies."""
    storage = get_storage()
    for call in db.scalars(select(Call).where(Call.is_sample)):
        storage.delete(call.storage_key)
        db.delete(call)
    db.commit()
    seed_samples(db, force=True)
    return list_calls(db=db, status=None, q=None, limit=100, offset=0)


@router.get("/{call_id}", response_model=CallDetail)
def get_call(call_id: str, db: Session = Depends(get_db)):
    return detail(get_call_or_404(db, call_id))


@router.post("/{call_id}/reanalyze", response_model=CallSummary, status_code=202)
def reanalyze(call_id: str, tasks: BackgroundTasks, db: Session = Depends(get_db)):
    get_call_or_404(db, call_id)
    # Claim the call atomically so two concurrent requests can't both start a task.
    claimed = db.execute(
        update(Call)
        .where(Call.id == call_id, Call.status.not_in(("queued", "processing")))
        .values(status="queued", error=None)
    ).rowcount
    db.commit()
    if not claimed:
        raise HTTPException(409, "This call is already being analysed")
    tasks.add_task(process_call, call_id)
    return summary(get_call_or_404(db, call_id))


@router.delete("/{call_id}", status_code=204)
def delete_call(call_id: str, db: Session = Depends(get_db)):
    call = get_call_or_404(db, call_id)
    get_storage().delete(call.storage_key)
    db.delete(call)
    db.commit()
    return Response(status_code=204)


@router.get("/{call_id}/file")
def download_file(call_id: str, db: Session = Depends(get_db)):
    """The original upload: audio for the player, or the transcript file."""
    call = get_call_or_404(db, call_id)
    storage = get_storage()
    path = storage.local_path(call.storage_key)
    if path is not None:
        if not path.exists():
            raise HTTPException(404, "File missing from storage")
        media = call.content_type if call.source == "audio" else "text/plain; charset=utf-8"
        return FileResponse(path, media_type=media, filename=call.original_filename)
    return RedirectResponse(storage.url(call.storage_key))
