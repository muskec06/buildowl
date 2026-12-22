from __future__ import annotations

import io
from collections.abc import Iterator
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

import boto3
import pytest
from moto import mock_aws
from PIL import Image

from buildowl.core.filetypes import UnsupportedFile, process_image, sniff
from buildowl.core.storage import (
    LocalDiskStore,
    MemoryStore,
    ObjectNotFound,
    ObjectStore,
    S3Store,
    make_store,
)


def jpeg_with_exif(orientation: int = 1, gps: bool = True, offset: str | None = None) -> bytes:
    img = Image.new("RGB", (800, 400), "orange")
    exif = Image.Exif()
    exif[0x0112] = orientation
    sub = exif.get_ifd(0x8769)
    sub[0x9003] = "2026:11:30 10:15:00"
    if offset:
        sub[0x9011] = offset
    if gps:
        g = exif.get_ifd(0x8825)
        g[1], g[2] = "N", (41.0, 0.0, 36.0)  # 41.01 N
        g[3], g[4] = "E", (28.0, 58.0, 48.0)  # 28.98 E
    out = io.BytesIO()
    img.save(out, format="JPEG", exif=exif)
    return out.getvalue()


@pytest.fixture
def s3() -> Iterator[S3Store]:
    with mock_aws():
        client = boto3.client("s3", region_name="eu-central-1")  # pyright: ignore[reportUnknownMemberType]
        client.create_bucket(
            Bucket="bo-test", CreateBucketConfiguration={"LocationConstraint": "eu-central-1"}
        )
        yield S3Store("bo-test", client)


@pytest.mark.parametrize("kind", ["memory", "local", "s3"])
async def test_store_contract(kind: str, tmp_path: Path, s3: S3Store) -> None:
    store: ObjectStore = {"memory": MemoryStore(), "local": LocalDiskStore(tmp_path), "s3": s3}[
        kind
    ]
    await store.put("org/ab/abc", b"hello", "text/plain")
    assert await store.exists("org/ab/abc")
    assert await store.get("org/ab/abc") == b"hello"
    url = await store.url("org/ab/abc", "rapor ş.pdf")
    assert (url is not None) == (kind == "s3")
    if url:
        assert "X-Amz-Signature" in url and "filename%2A%3DUTF-8" in url
    await store.delete("org/ab/abc")
    await store.delete("org/ab/abc")  # idempotent
    assert not await store.exists("org/ab/abc")
    with pytest.raises(ObjectNotFound):
        await store.get("org/ab/abc")
    with pytest.raises(ValueError):
        await store.put("../escape", b"x", "text/plain")


async def test_configured_s3_store_signs_links_with_the_current_version(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    for key, value in {
        "BUILDOWL_STORAGE": "s3", "BUILDOWL_S3_BUCKET": "bo", "BUILDOWL_S3_REGION": "us-east-1",
        "BUILDOWL_S3_ENDPOINT": "https://depo.example.com", "AWS_ACCESS_KEY_ID": "ornek",
        "AWS_SECRET_ACCESS_KEY": "ornek",
    }.items():  # fmt: skip
        monkeypatch.setenv(key, value)
    url = await make_store().url("org/ab/abc", "rapor.pdf")
    assert url and url.startswith("https://depo.example.com/bo/org/ab/abc?")
    assert "X-Amz-Signature=" in url and "AWSAccessKeyId" not in url


async def test_refused_s3_credentials_are_not_a_missing_file(
    s3: S3Store, monkeypatch: pytest.MonkeyPatch
) -> None:
    def refuse(**_: Any) -> None:
        raise s3.client.exceptions.ClientError(
            {"Error": {"Code": "403"}, "ResponseMetadata": {"HTTPStatusCode": 403}},  # pyright: ignore[reportArgumentType]
            "HeadObject",
        )

    monkeypatch.setattr(s3.client, "head_object", refuse)
    with pytest.raises(s3.client.exceptions.ClientError):
        await s3.exists("org/ab/abc")


async def test_missing_bucket_is_not_a_missing_file(s3: S3Store) -> None:
    # the read of the server check (ops): "no such object" is healthy, "no such bucket" is not
    with pytest.raises(ObjectNotFound):
        await s3.get("ops-probe")
    with pytest.raises(s3.client.exceptions.ClientError):
        await S3Store("yok", s3.client).get("ops-probe")


def test_sniff() -> None:
    assert sniff(b"%PDF-1.7 ...", "Hakediş.PDF") == "application/pdf"
    assert sniff(jpeg_with_exif(), "foto.jpeg") == "image/jpeg"
    assert sniff(b"a;b\n1;2", "liste.csv") == "text/csv"
    with pytest.raises(UnsupportedFile):
        sniff(b"%PDF-1.7", "rapor.exe")  # extension mismatch
    with pytest.raises(UnsupportedFile):
        sniff(b"MZ\x90\x00", "rapor.pdf")  # executable renamed
    with pytest.raises(UnsupportedFile):
        sniff(b"PK\x03\x04garbage", "tablo.xlsx")


def test_xlsx_is_recognised() -> None:
    from openpyxl import Workbook

    out = io.BytesIO()
    Workbook().save(out)
    assert sniff(out.getvalue(), "t.xlsx").endswith("spreadsheetml.sheet")


def test_image_processing() -> None:
    info = process_image(jpeg_with_exif(orientation=6))  # rotated 90° by the camera
    assert (info.width, info.height) == (400, 800)  # upright
    with Image.open(io.BytesIO(info.thumbnail)) as thumb:
        assert thumb.format == "JPEG" and max(thumb.size) <= 400 and thumb.size[1] > thumb.size[0]
    assert info.taken_at == datetime(2026, 11, 30, 7, 15, tzinfo=UTC)  # Istanbul local -> UTC
    assert (info.latitude, info.longitude) == (Decimal("41.01"), Decimal("28.98"))

    with_offset = process_image(jpeg_with_exif(gps=False, offset="+01:00"))
    assert with_offset.taken_at == datetime(2026, 11, 30, 9, 15, tzinfo=UTC)
    assert with_offset.latitude is None
