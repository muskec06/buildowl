"""Content sniffing (magic bytes) and image processing: thumbnails, EXIF time and location.

The client's Content-Type is never trusted: the type comes from the bytes and must match the
file extension.
"""

from __future__ import annotations

import io
import unicodedata
import zipfile
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import PurePath
from typing import Any
from zoneinfo import ZoneInfo

from PIL import Image, ImageOps

THUMB_SIZE = (400, 400)
IMAGE_TYPES = frozenset({"image/jpeg", "image/png", "image/webp"})
ZIP_TYPES = {
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}
TEXT_TYPES = {".csv": "text/csv", ".txt": "text/plain"}
EXTENSIONS = {
    "application/pdf": {".pdf"},
    "image/jpeg": {".jpg", ".jpeg"},
    "image/png": {".png"},
    "image/webp": {".webp"},
    **{t: {ext} for ext, t in ZIP_TYPES.items()},
    **{t: {ext} for ext, t in TEXT_TYPES.items()},
}


class UnsupportedFile(ValueError):
    pass


def sniff(data: bytes, filename: str) -> str:
    """Detected MIME type, checked against the extension."""
    ext = PurePath(filename).suffix.lower()
    kind: str | None = None
    if data.startswith(b"%PDF-"):
        kind = "application/pdf"
    elif data.startswith(b"\xff\xd8\xff"):
        kind = "image/jpeg"
    elif data.startswith(b"\x89PNG\r\n\x1a\n"):
        kind = "image/png"
    elif data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        kind = "image/webp"
    elif data.startswith(b"PK\x03\x04") and ext in ZIP_TYPES:
        try:
            names = zipfile.ZipFile(io.BytesIO(data)).namelist()
        except zipfile.BadZipFile:
            names = []
        if "[Content_Types].xml" in names:
            kind = ZIP_TYPES[ext]
    elif ext in TEXT_TYPES:
        try:
            data.decode("utf-8")
            kind = TEXT_TYPES[ext]
        except UnicodeDecodeError:
            kind = None
    if kind is None or ext not in EXTENSIONS[kind]:
        raise UnsupportedFile(f"unsupported or mismatched file type: {filename}")
    return kind


@dataclass(frozen=True, slots=True)
class ImageInfo:
    width: int
    height: int
    thumbnail: bytes  # JPEG, orientation corrected
    taken_at: datetime | None
    latitude: Decimal | None
    longitude: Decimal | None


def _ratio(value: Any) -> float:
    return float(value)


def _gps(gps: dict[int, Any]) -> tuple[Decimal | None, Decimal | None]:
    def coord(values: Any, ref: Any, negative: str) -> Decimal | None:
        if not values or len(values) != 3:
            return None
        deg = _ratio(values[0]) + _ratio(values[1]) / 60 + _ratio(values[2]) / 3600
        if str(ref).upper() == negative:
            deg = -deg
        return Decimal(str(round(deg, 6)))

    return coord(gps.get(2), gps.get(1), "S"), coord(gps.get(4), gps.get(3), "W")


def _taken_at(exif: Image.Exif, tz: str) -> datetime | None:
    sub = exif.get_ifd(0x8769)
    raw = sub.get(0x9003) or exif.get(0x0132)  # DateTimeOriginal, DateTime
    if not raw:
        return None
    try:
        local = datetime.strptime(str(raw).strip(), "%Y:%m:%d %H:%M:%S")
    except ValueError:
        return None
    offset = sub.get(0x9011)  # OffsetTimeOriginal, e.g. "+03:00"
    if offset:
        try:
            return datetime.fromisoformat(local.isoformat() + str(offset)).astimezone(UTC)
        except ValueError:
            pass
    return local.replace(tzinfo=ZoneInfo(tz)).astimezone(UTC)


def process_image(data: bytes, tz: str = "Europe/Istanbul") -> ImageInfo:
    """EXIF without offset is read as the org's local time (cameras store local time)."""
    with Image.open(io.BytesIO(data)) as img:
        exif = img.getexif()
        upright = ImageOps.exif_transpose(img)
        width, height = upright.size
        thumb = upright.convert("RGB")
        thumb.thumbnail(THUMB_SIZE)
        out = io.BytesIO()
        thumb.save(out, format="JPEG", quality=82)
    lat, lon = _gps(dict(exif.get_ifd(0x8825)))
    return ImageInfo(width, height, out.getvalue(), _taken_at(exif, tz), lat, lon)


def _ascii(text: str) -> str:
    """EXIF ASCII tags: transliterate (ş → s, İ → I) and drop what is left."""
    plain = unicodedata.normalize("NFKD", text.replace("ı", "i").replace("İ", "I"))
    return plain.encode("ascii", "ignore").decode("ascii")


def image_taken_at(data: bytes, tz: str = "Europe/Istanbul") -> datetime | None:
    """EXIF capture time (UTC) of an image, None when absent or unreadable."""
    try:
        with Image.open(io.BytesIO(data)) as img:
            return _taken_at(img.getexif(), tz)
    except (OSError, ValueError):
        return None


def stamp_jpeg(
    data: bytes, *, description: str, artist: str, taken_at: datetime, tz: str = "Europe/Istanbul"
) -> bytes:
    """Write who/what/when into a JPEG's EXIF so the file explains itself outside the app.

    Existing tags are kept (an existing capture time wins); pixels are re-encoded with the
    original quantization tables. Other formats are returned unchanged."""
    with Image.open(io.BytesIO(data)) as img:
        if img.format != "JPEG":
            return data
        exif = img.getexif()
        exif[0x010E] = _ascii(description)  # ImageDescription
        exif[0x013B] = _ascii(artist)  # Artist
        exif[0x0131] = "BuildOwl"  # Software
        sub = exif.get_ifd(0x8769)
        if not sub.get(0x9003):
            local = taken_at.astimezone(ZoneInfo(tz))
            sub[0x9003] = local.strftime("%Y:%m:%d %H:%M:%S")  # DateTimeOriginal
            sub[0x9011] = local.strftime("%z")[:3] + ":" + local.strftime("%z")[3:]
        out = io.BytesIO()
        img.save(out, format="JPEG", quality="keep", exif=exif.tobytes())
    return out.getvalue()
