"""Where uploaded files live: local disk by default, S3 when ``S3_BUCKET`` is set."""

from __future__ import annotations

import uuid
from functools import lru_cache
from pathlib import Path
from typing import Protocol

from ..config import get_settings


class Storage(Protocol):
    kind: str

    def save(self, key: str, data: bytes, content_type: str | None) -> None: ...
    def read(self, key: str) -> bytes: ...
    def delete(self, key: str) -> None: ...
    def local_path(self, key: str) -> Path | None: ...
    def url(self, key: str) -> str | None: ...


def new_key(filename: str) -> str:
    suffix = Path(filename).suffix.lower()[:10]
    return f"{uuid.uuid4().hex}{suffix}"


class LocalStorage:
    kind = "local"

    def __init__(self, root: Path) -> None:
        self.root = root.resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def _path(self, key: str) -> Path:
        path = (self.root / key).resolve()
        if path.parent != self.root:  # keys are flat; refuse anything that escapes
            raise ValueError("invalid storage key")
        return path

    def save(self, key: str, data: bytes, content_type: str | None) -> None:
        self._path(key).write_bytes(data)

    def read(self, key: str) -> bytes:
        return self._path(key).read_bytes()

    def delete(self, key: str) -> None:
        self._path(key).unlink(missing_ok=True)

    def local_path(self, key: str) -> Path | None:
        return self._path(key)

    def url(self, key: str) -> str | None:
        return None


class S3Storage:
    kind = "s3"

    def __init__(self, bucket: str, prefix: str, region: str | None, endpoint: str | None) -> None:
        import boto3  # optional dependency, see requirements-optional.txt

        self.bucket, self.prefix = bucket, prefix
        self.client = boto3.client("s3", region_name=region, endpoint_url=endpoint)

    def save(self, key: str, data: bytes, content_type: str | None) -> None:
        extra = {"ContentType": content_type} if content_type else {}
        self.client.put_object(Bucket=self.bucket, Key=self.prefix + key, Body=data, **extra)

    def read(self, key: str) -> bytes:
        return self.client.get_object(Bucket=self.bucket, Key=self.prefix + key)["Body"].read()

    def delete(self, key: str) -> None:
        self.client.delete_object(Bucket=self.bucket, Key=self.prefix + key)

    def local_path(self, key: str) -> Path | None:
        return None

    def url(self, key: str) -> str | None:
        return self.client.generate_presigned_url(
            "get_object", Params={"Bucket": self.bucket, "Key": self.prefix + key}, ExpiresIn=900
        )


@lru_cache
def get_storage() -> Storage:
    s = get_settings()
    if s.s3_bucket:
        return S3Storage(s.s3_bucket, s.s3_prefix, s.aws_region, s.s3_endpoint_url)
    return LocalStorage(s.storage_dir)
