"""Load the bundled sample calls into an empty database."""

from __future__ import annotations

import logging
import re
from datetime import UTC, datetime, timedelta
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..config import BACKEND_DIR
from ..models import Call
from .pipeline import analyse_call
from .storage import get_storage, new_key

SAMPLES_DIR = BACKEND_DIR / "samples"
log = logging.getLogger(__name__)


def sample_title(path: Path, text: str) -> str:
    m = re.search(r"^(?:#|NOTE)\s*title:\s*(.+)$", text, re.MULTILINE)
    if m:
        return m.group(1).strip()
    return re.sub(r"^\d+-", "", path.stem).replace("-", " ").capitalize()


def seed_samples(db: Session, force: bool = False) -> int:
    if not force and db.scalar(select(func.count()).select_from(Call)):
        return 0
    storage = get_storage()
    paths = [p for p in sorted(SAMPLES_DIR.glob("*")) if p.suffix in {".txt", ".vtt", ".srt"}]
    now = datetime.now(UTC)
    added = 0
    for i, path in enumerate(paths):
        data = path.read_bytes()
        key = new_key(path.name)
        storage.save(key, data, "text/plain")
        call = Call(
            title=sample_title(path, data.decode("utf-8")),
            source="transcript",
            original_filename=path.name,
            storage_key=key,
            content_type="text/plain",
            is_sample=True,
            # Spread the samples over the past few days so the list reads naturally.
            created_at=now - timedelta(hours=9 * (len(paths) - i)),
        )
        db.add(call)
        db.flush()
        analyse_call(db, call)
        added += 1
    db.commit()
    log.info("seeded %d sample calls", added)
    return added
