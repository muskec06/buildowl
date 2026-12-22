"""Object storage behind one interface (D-008): local disk, S3-compatible, in-memory (tests).

Keys are opaque paths such as `<org_id>/ab/<sha256>`; the backend is chosen by configuration.
"""

from __future__ import annotations

import asyncio
import os
from pathlib import Path, PurePosixPath
from typing import TYPE_CHECKING, Protocol
from urllib.parse import quote

from buildowl.core import config

if TYPE_CHECKING:
    from mypy_boto3_s3 import S3Client


class ObjectNotFound(LookupError):
    pass


class ObjectStore(Protocol):
    async def put(self, key: str, data: bytes, content_type: str) -> None: ...
    async def get(self, key: str) -> bytes: ...
    async def delete(self, key: str) -> None: ...
    async def exists(self, key: str) -> bool: ...
    async def url(self, key: str, filename: str, expires: int = 300) -> str | None:
        """A time-limited direct download URL, or None when the API must stream the bytes."""
        ...


def _safe_key(key: str) -> str:
    path = PurePosixPath(key)
    if path.is_absolute() or ".." in path.parts or not key:
        raise ValueError(f"invalid object key {key!r}")
    return str(path)


class MemoryStore:
    def __init__(self) -> None:
        self.objects: dict[str, tuple[bytes, str]] = {}

    async def put(self, key: str, data: bytes, content_type: str) -> None:
        self.objects[_safe_key(key)] = (data, content_type)

    async def get(self, key: str) -> bytes:
        try:
            return self.objects[_safe_key(key)][0]
        except KeyError:
            raise ObjectNotFound(key) from None

    async def delete(self, key: str) -> None:
        self.objects.pop(_safe_key(key), None)

    async def exists(self, key: str) -> bool:
        return _safe_key(key) in self.objects

    async def url(self, key: str, filename: str, expires: int = 300) -> str | None:
        return None


class LocalDiskStore:
    """Files under `root`; written to a temp name and renamed (no partial objects)."""

    def __init__(self, root: Path) -> None:
        self.root = root

    def _path(self, key: str) -> Path:
        return self.root / _safe_key(key)

    async def put(self, key: str, data: bytes, content_type: str) -> None:
        path = self._path(key)

        def write() -> None:
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix(path.suffix + f".tmp{os.getpid()}")
            tmp.write_bytes(data)
            tmp.replace(path)

        await asyncio.to_thread(write)

    async def get(self, key: str) -> bytes:
        try:
            return await asyncio.to_thread(self._path(key).read_bytes)
        except FileNotFoundError:
            raise ObjectNotFound(key) from None

    async def delete(self, key: str) -> None:
        await asyncio.to_thread(self._path(key).unlink, True)

    async def exists(self, key: str) -> bool:
        return await asyncio.to_thread(self._path(key).is_file)

    async def url(self, key: str, filename: str, expires: int = 300) -> str | None:
        return None


class S3Store:
    """Any S3-compatible service (AWS, MinIO, provider object storage)."""

    def __init__(self, bucket: str, client: S3Client) -> None:
        self.bucket = bucket
        self.client = client

    async def put(self, key: str, data: bytes, content_type: str) -> None:
        await asyncio.to_thread(
            self.client.put_object,
            Bucket=self.bucket, Key=_safe_key(key), Body=data, ContentType=content_type,
        )  # fmt: skip

    async def get(self, key: str) -> bytes:
        try:
            obj = await asyncio.to_thread(self.client.get_object, Bucket=self.bucket, Key=key)
        except self.client.exceptions.NoSuchKey:
            raise ObjectNotFound(key) from None
        return await asyncio.to_thread(obj["Body"].read)

    async def delete(self, key: str) -> None:
        await asyncio.to_thread(self.client.delete_object, Bucket=self.bucket, Key=_safe_key(key))

    async def exists(self, key: str) -> bool:
        try:
            await asyncio.to_thread(self.client.head_object, Bucket=self.bucket, Key=key)
        except self.client.exceptions.ClientError as exc:
            # Only "not there" is an answer; refused credentials must not look like a lost file.
            if exc.response.get("ResponseMetadata", {}).get("HTTPStatusCode") == 404:
                return False
            raise
        return True

    async def url(self, key: str, filename: str, expires: int = 300) -> str | None:
        return await asyncio.to_thread(
            self.client.generate_presigned_url,
            "get_object",
            Params={
                "Bucket": self.bucket,
                "Key": _safe_key(key),
                "ResponseContentDisposition": f"attachment; filename*=UTF-8''{_quote(filename)}",
            },
            ExpiresIn=expires,
        )


def _quote(filename: str) -> str:
    return quote(filename, safe="")


def make_store() -> ObjectStore:
    backend = config.storage_backend()
    if backend == "memory":
        return MemoryStore()
    if backend == "local":
        return LocalDiskStore(config.storage_path())
    if backend == "s3":
        import boto3
        from botocore.config import Config

        settings = config.s3_settings()
        if not settings["bucket"]:
            raise RuntimeError("BUILDOWL_S3_BUCKET is required for BUILDOWL_STORAGE=s3")
        client: S3Client = boto3.client(  # pyright: ignore[reportUnknownMemberType]
            "s3", endpoint_url=settings["endpoint_url"], region_name=settings["region"],
            # boto3 still signs links with the old version by default; current stores refuse it
            config=Config(signature_version="s3v4"),
        )  # fmt: skip
        return S3Store(settings["bucket"], client)
    raise RuntimeError(f"unknown BUILDOWL_STORAGE {backend!r}")
