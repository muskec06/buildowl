"""Virus scan of uploaded files by a ClamAV server (D-168). Off unless BUILDOWL_CLAMAV
("host:port" of clamd) is set; when it is on, a file that cannot be scanned is not stored."""

from __future__ import annotations

import asyncio
import logging
import struct

from buildowl.core.config import clamav_address

log = logging.getLogger("buildowl.antivirus")
CHUNK = 64 * 1024
TIMEOUT = 60.0


class FileInfected(Exception):
    pass


class ScanUnavailable(Exception):
    """clamd does not answer, or could not scan the file."""


async def _ask(host: str, port: int, request: bytes, data: bytes | None = None) -> str:
    reader, writer = await asyncio.open_connection(host, port)
    try:
        writer.write(request)
        if data is not None:
            for start in range(0, len(data), CHUNK):
                part = data[start : start + CHUNK]
                writer.write(struct.pack("!I", len(part)) + part)
                await writer.drain()
            writer.write(struct.pack("!I", 0))
        await writer.drain()
        return (await reader.read(4096)).rstrip(b"\0\n").decode(errors="replace")
    finally:
        writer.close()


async def scan(data: bytes) -> None:
    """Returns when the file is clean or scanning is off."""
    address = clamav_address()
    if address is None:
        return
    try:
        answer = await asyncio.wait_for(_ask(*address, b"zINSTREAM\0", data), TIMEOUT)
    except (OSError, TimeoutError) as exc:
        log.error("virus scanner does not answer: %s", type(exc).__name__)
        raise ScanUnavailable from None
    if answer.endswith(" FOUND"):
        log.warning("infected upload refused: %s", answer)
        raise FileInfected(answer)
    if not answer.endswith(" OK"):
        log.error("virus scanner: %s", answer)
        raise ScanUnavailable(answer)


async def available() -> bool:
    """False only when scanning is on and clamd does not answer (operations checks)."""
    address = clamav_address()
    if address is None:
        return True
    try:
        return await asyncio.wait_for(_ask(*address, b"zPING\0"), 5.0) == "PONG"
    except (OSError, TimeoutError):
        return False
