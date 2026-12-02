"""Runtime settings, read from environment variables or ``backend/.env``."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BACKEND_DIR / ".env", extra="ignore")

    # SQLite by default, so the app runs with zero external services.
    database_url: str = f"sqlite:///{BACKEND_DIR / 'data' / 'sentimentflow.db'}"

    # Uploaded files go to local disk unless an S3 bucket is configured.
    storage_dir: Path = BACKEND_DIR / "data" / "uploads"
    s3_bucket: str | None = None
    s3_prefix: str = "calls/"
    aws_region: str | None = None
    s3_endpoint_url: str | None = None

    # Audio transcription: "auto" uses faster-whisper when it is installed,
    # "faster-whisper" or "openai" force one, "none" disables audio uploads.
    transcriber: str = "auto"
    whisper_model: str = "base"
    whisper_device: str = "cpu"
    whisper_compute_type: str = "int8"
    openai_api_key: str | None = None
    openai_base_url: str = "https://api.openai.com/v1"
    openai_transcribe_model: str = "whisper-1"

    max_upload_mb: int = 50
    seed_demo: bool = True
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    # Built frontend served by the API process when present (one-process mode).
    frontend_dist: Path = BACKEND_DIR.parent / "frontend" / "dist"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
