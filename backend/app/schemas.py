from datetime import UTC, datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class QACriterion(BaseModel):
    key: str
    label: str
    max_points: float
    points: float | None
    applicable: bool
    evidence: str


class MomentOut(BaseModel):
    type: str
    severity: str
    segment: int
    time: float
    speaker: str
    text: str
    detail: str


class SegmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    idx: int
    speaker: str
    start: float
    end: float
    text: str
    sentiment: float
    label: str
    trend: float | None


class CallSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    created_at: datetime
    title: str
    source: str
    original_filename: str | None
    is_sample: bool
    status: str
    error: str | None
    duration_sec: float | None
    qa_score: float | None
    qa_grade: str | None
    avg_sentiment: float | None
    start_sentiment: float | None
    end_sentiment: float | None
    outcome: str | None
    flags: list[str] = []

    @field_validator("created_at")
    @classmethod
    def _assume_utc(cls, value: datetime) -> datetime:
        # SQLite drops the timezone; timestamps are always stored in UTC.
        return value if value.tzinfo else value.replace(tzinfo=UTC)


class CallDetail(CallSummary):
    timing_estimated: bool
    language: str | None
    summary: str | None
    keywords: list[str] | None
    qa_breakdown: list[QACriterion] | None
    moments: list[MomentOut] | None
    segments: list[SegmentOut]
    has_media: bool


class CallList(BaseModel):
    items: list[CallSummary]
    total: int


class TextCallIn(BaseModel):
    title: str | None = Field(default=None, max_length=200)
    transcript: str = Field(min_length=1, max_length=500_000)


class Stats(BaseModel):
    total_calls: int
    analyzed: int
    pending: int
    failed: int
    avg_qa_score: float | None
    avg_sentiment: float | None
    resolution_rate: float | None
    flagged_calls: int
    grade_counts: dict[str, int]
    outcome_counts: dict[str, int]
    moment_counts: dict[str, int]


class AppConfig(BaseModel):
    storage: str
    transcriber: str
    transcriber_detail: str
    max_upload_mb: int
    audio_extensions: list[str]
    transcript_extensions: list[str]
