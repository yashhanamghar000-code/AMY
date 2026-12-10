"""
File storage for generated images.

Keys look like ``workspaces/<workspace_id>/images/<asset_id>.png``.

* local (default): files under STORAGE_PATH. One server only, unless the
  folder is a shared volume.
* s3: any S3-compatible bucket (install requirements/s3.txt). Required
  when several API/worker instances run.
"""

import asyncio
import shutil
from abc import ABC, abstractmethod
from pathlib import Path

from app.core.config import get_settings


class FileStorage(ABC):
    @abstractmethod
    async def save(self, local_path: Path, key: str, mime_type: str) -> str: ...

    @abstractmethod
    async def read(self, key: str) -> bytes: ...

    @abstractmethod
    async def delete(self, key: str) -> None: ...

    async def public_url(self, key: str) -> str | None:
        """A time-limited URL when the backend supports it."""

        return None


class LocalStorage(FileStorage):
    def __init__(self, root: Path) -> None:
        self.root = root.resolve()

    def _path(self, key: str) -> Path:
        path = (self.root / key).resolve()
        if self.root not in path.parents:
            raise ValueError("Invalid storage key.")
        return path

    async def save(self, local_path: Path, key: str, mime_type: str) -> str:
        target = self._path(key)
        target.parent.mkdir(parents=True, exist_ok=True)
        if Path(local_path).resolve() != target:
            await asyncio.to_thread(shutil.move, str(local_path), str(target))
        return key

    async def read(self, key: str) -> bytes:
        return await asyncio.to_thread(self._path(key).read_bytes)

    async def delete(self, key: str) -> None:
        path = self._path(key)
        if path.exists():
            await asyncio.to_thread(path.unlink)


class S3Storage(FileStorage):  # pragma: no cover - needs a bucket
    def __init__(self, bucket: str, region: str | None, endpoint_url: str | None) -> None:
        try:
            import boto3
        except ImportError as exc:
            raise RuntimeError("Install requirements/s3.txt to use STORAGE_BACKEND=s3.") from exc
        self.bucket = bucket
        # Credentials come from the standard AWS environment / instance role.
        self.client = boto3.client("s3", region_name=region, endpoint_url=endpoint_url)

    async def save(self, local_path: Path, key: str, mime_type: str) -> str:
        await asyncio.to_thread(
            self.client.upload_file,
            str(local_path),
            self.bucket,
            key,
            ExtraArgs={"ContentType": mime_type},
        )
        Path(local_path).unlink(missing_ok=True)
        return key

    async def read(self, key: str) -> bytes:
        response = await asyncio.to_thread(self.client.get_object, Bucket=self.bucket, Key=key)
        return await asyncio.to_thread(response["Body"].read)

    async def delete(self, key: str) -> None:
        await asyncio.to_thread(self.client.delete_object, Bucket=self.bucket, Key=key)

    async def public_url(self, key: str) -> str | None:
        return await asyncio.to_thread(
            self.client.generate_presigned_url,
            "get_object",
            Params={"Bucket": self.bucket, "Key": key},
            ExpiresIn=900,
        )


_storage: FileStorage | None = None


def get_storage() -> FileStorage:
    global _storage
    if _storage is None:
        settings = get_settings()
        if settings.storage_backend == "s3":
            if not settings.s3_bucket:
                raise RuntimeError("S3_BUCKET is required for STORAGE_BACKEND=s3.")
            _storage = S3Storage(settings.s3_bucket, settings.s3_region, settings.s3_endpoint_url)
        else:
            _storage = LocalStorage(settings.storage_path)
    return _storage


def reset_storage() -> None:
    global _storage
    _storage = None
