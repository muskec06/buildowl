from __future__ import annotations

import asyncio
import struct
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import pytest

from buildowl.core import antivirus

# The harmless test string every scanner knows, split so that this file is not reported itself.
EICAR = rb"X5O!P%@AP[4\PZX54(P^)7CC)7}$" + b"EICAR-STANDARD-ANTIVIRUS-TEST-FILE!$H+H*"


@asynccontextmanager
async def clamd(broken: bool = False) -> AsyncIterator[str]:
    """Speaks the part of the clamd protocol the client uses."""

    async def serve(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        command = await reader.readuntil(b"\0")
        data = b""
        if command == b"zINSTREAM\0":
            while size := struct.unpack("!I", await reader.readexactly(4))[0]:
                data += await reader.readexactly(size)
        found = b"stream: Eicar-Test FOUND\0" if EICAR in data else b"stream: OK\0"
        answer = b"PONG\0" if command == b"zPING\0" else found
        writer.write(b"INSTREAM size limit exceeded. ERROR\0" if broken else answer)
        await writer.drain()
        writer.close()

    server = await asyncio.start_server(serve, "127.0.0.1", 0)
    async with server:
        yield f"127.0.0.1:{server.sockets[0].getsockname()[1]}"


async def test_infected_files_are_found(monkeypatch: pytest.MonkeyPatch) -> None:
    async with clamd() as address:
        monkeypatch.setenv("BUILDOWL_CLAMAV", address)
        assert await antivirus.available()
        await antivirus.scan(b"x" * 200_000)
        with pytest.raises(antivirus.FileInfected):
            await antivirus.scan(b"x" * 100_000 + EICAR)


async def test_a_file_that_cannot_be_scanned_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    async with clamd(broken=True) as address:
        monkeypatch.setenv("BUILDOWL_CLAMAV", address)
        with pytest.raises(antivirus.ScanUnavailable):
            await antivirus.scan(b"x")
    assert not await antivirus.available()  # stopped by now
    with pytest.raises(antivirus.ScanUnavailable):
        await antivirus.scan(b"x")


async def test_off_by_default(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("BUILDOWL_CLAMAV", raising=False)
    await antivirus.scan(EICAR)
    assert await antivirus.available()
