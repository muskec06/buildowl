"""Verified backups and restore (PROJECT.md section 7 "İşletim", D-101).

A backup is a folder `buildowl-<UTC stamp>/` holding
- `db.dump`: pg_dump custom format (no owner, no privileges),
- `files/<key>`: every stored object the database refers to (attachments, thumbnails),
- `manifest.json`: format, app version, migration revision, per-table fingerprints (row count +
  md5 of the ordered rows) and per-file size + sha256.

Each backup is restored into a throwaway database and its fingerprints compared before the
manifest is written: a folder without `manifest.json` is not a valid backup. Restore needs an
empty database, then checks the same fingerprints and puts missing objects back.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
import re
import shutil
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import URL, make_url
from sqlalchemy.ext.asyncio import AsyncConnection

from buildowl import __version__
from buildowl.core.db import make_engine
from buildowl.core.storage import ObjectStore

FORMAT = 1
PREFIX = "buildowl-"
MANIFEST = "manifest.json"
DUMP = "db.dump"
FILES = "files"

Fingerprints = dict[str, list[Any]]  # table -> [rows, md5]


class BackupError(RuntimeError):
    pass


@dataclass(frozen=True, slots=True)
class FileEntry:
    key: str
    size: int
    sha256: str
    content_type: str


def _sync_url(url: str | URL) -> URL:
    return make_url(str(url) if isinstance(url, str) else url.render_as_string(False))


def _pg_env(url: URL) -> dict[str, str]:
    env = dict(os.environ)
    if url.password:
        env["PGPASSWORD"] = str(url.password)
    return env


def _pg_args(url: URL, database: str | None = None) -> list[str]:
    args = ["-h", url.host or "localhost", "-p", str(url.port or 5432)]
    if url.username:
        args += ["-U", url.username]
    return [*args, "-d", database or url.database or "postgres"]


async def _run(cmd: Sequence[str], env: dict[str, str]) -> None:
    proc = await asyncio.create_subprocess_exec(
        *cmd, env=env, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
    )
    _, err = await proc.communicate()
    if proc.returncode != 0:
        raise BackupError(f"{cmd[0]} failed: {err.decode(errors='replace').strip()[-2000:]}")


async def _admin(url: URL, sql: str) -> None:
    engine = make_engine(url.set(database="postgres").render_as_string(False))
    try:
        async with engine.connect() as conn:
            await conn.execution_options(isolation_level="AUTOCOMMIT")
            await conn.execute(text(sql))
    finally:
        await engine.dispose()


async def fingerprints(url: str | URL) -> tuple[str | None, Fingerprints]:
    """(alembic revision, {table: [rows, md5 of rows ordered by their text]})."""
    engine = make_engine(_sync_url(url).render_as_string(False))
    try:
        async with engine.connect() as conn:
            return await _fingerprints(conn)
    finally:
        await engine.dispose()


async def _fingerprints(conn: AsyncConnection) -> tuple[str | None, Fingerprints]:
    out: Fingerprints = {}
    revision: str | None = None
    await conn.execute(text("SET TIME ZONE 'UTC'"))
    tables = (
        await conn.execute(
            text(
                "SELECT table_name FROM information_schema.tables "
                "WHERE table_schema = 'public' AND table_type = 'BASE TABLE' "
                "ORDER BY table_name"
            )
        )
    ).scalars()
    for table in list(tables):
        name = str(table)
        quoted = '"' + name.replace('"', '""') + '"'
        row = (
            await conn.execute(
                text(
                    f"SELECT count(*), md5(coalesce(string_agg(t::text, '|' "
                    f"ORDER BY t::text), '')) FROM {quoted} t"
                )
            )
        ).one()
        out[name] = [int(row[0]), str(row[1])]
    if "alembic_version" in out:
        revision = (await conn.execute(text("SELECT version_num FROM alembic_version"))).scalar()
    return revision, out


async def referenced_files(url: URL) -> list[tuple[str, str]]:
    """(storage key, content type) of every object the database refers to."""
    engine = make_engine(url.render_as_string(False))
    try:
        async with engine.connect() as conn:
            return await _referenced_files(conn)
    finally:
        await engine.dispose()


async def _referenced_files(conn: AsyncConnection) -> list[tuple[str, str]]:
    rows = await conn.execute(
        text(
            "SELECT storage_key, content_type FROM core_attachment "
            "UNION SELECT thumbnail_key, 'image/jpeg' FROM core_attachment "
            "WHERE thumbnail_key IS NOT NULL ORDER BY 1"
        )
    )
    return [(str(k), str(c)) for k, c in rows]


def _stamp(now: datetime) -> str:
    return now.astimezone(UTC).strftime("%Y%m%dT%H%M%SZ")


def _file_path(root: Path, key: str) -> Path:
    path = (root / FILES / key).resolve()
    if not path.is_relative_to((root / FILES).resolve()):
        raise BackupError(f"unsafe storage key {key!r}")
    return path


async def _dump(db: URL, target: Path) -> tuple[str | None, Fingerprints, list[tuple[str, str]]]:
    """pg_dump, fingerprints and file list of one exported snapshot: people keep working while
    the backup runs, and their writes must not look like a damaged dump (D-142)."""
    engine = make_engine(db.render_as_string(False))
    try:
        async with engine.connect() as conn:
            await conn.execution_options(isolation_level="REPEATABLE READ")
            snapshot = str((await conn.execute(text("SELECT pg_export_snapshot()"))).scalar_one())
            await _run(
                ["pg_dump", "-Fc", "--no-owner", "--no-privileges", f"--snapshot={snapshot}",
                 "-f", str(target), *_pg_args(db)],
                _pg_env(db),
            )  # fmt: skip
            revision, tables = await _fingerprints(conn)
            return revision, tables, await _referenced_files(conn)
    finally:
        await engine.dispose()


async def create_backup(
    root: Path,
    *,
    url: str | URL,
    store: ObjectStore | None,
    now: datetime | None = None,
) -> Path:
    """Dump, copy files (unless `store` is None), verify in a throwaway database, then write
    the manifest. Returns the backup folder."""
    db = _sync_url(url)
    moment = now or datetime.now(UTC)
    folder = root / f"{PREFIX}{_stamp(moment)}"
    if folder.exists():
        raise BackupError(f"{folder} already exists")
    await check_client(db)
    folder.mkdir(parents=True)
    try:
        revision, tables, referenced = await _dump(db, folder / DUMP)
        files: list[FileEntry] = []
        if store is not None:
            for key, content_type in referenced:
                data = await store.get(key)
                path = _file_path(folder, key)
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
                digest = hashlib.sha256(data).hexdigest()
                files.append(FileEntry(key, len(data), digest, content_type))
        await _verify_dump(db, folder / DUMP, tables, moment)
        manifest = {
            "format": FORMAT,
            "app_version": __version__,
            "created_at": moment.astimezone(UTC).isoformat(),
            "revision": revision,
            "tables": tables,
            "files_included": store is not None,
            "files": [_entry(e) for e in files],
        }
        (folder / MANIFEST).write_text(json.dumps(manifest, indent=1), encoding="utf-8")
    except BaseException:
        shutil.rmtree(folder, ignore_errors=True)
        raise
    return folder


def _entry(e: FileEntry) -> dict[str, Any]:
    return {"key": e.key, "size": e.size, "sha256": e.sha256, "content_type": e.content_type}


async def _major(cmd: Sequence[str]) -> int:
    proc = await asyncio.create_subprocess_exec(
        *cmd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
    )
    out, _ = await proc.communicate()
    match = re.search(r"(\d+)(?:\.\d+)?", out.decode())
    if proc.returncode != 0 or match is None:
        raise BackupError(f"cannot read the version of {cmd[0]}")
    return int(match.group(1))


async def check_client(db: URL) -> None:
    """pg_restore must not be newer than the server: a newer one emits settings an older
    server rejects (e.g. 17 → 16: transaction_timeout)."""
    client = await _major(["pg_restore", "--version"])
    engine = make_engine(db.render_as_string(False))
    try:
        async with engine.connect() as conn:
            server = (
                int((await conn.execute(text("SHOW server_version_num"))).scalar_one()) // 10000
            )
    finally:
        await engine.dispose()
    if client > server:
        raise BackupError(
            f"pg_restore {client} cannot restore into PostgreSQL {server}: "
            f"install postgresql-client-{server}"
        )


async def _verify_dump(db: URL, dump: Path, expected: Fingerprints, moment: datetime) -> None:
    name = f"{db.database}_verify_{_stamp(moment).lower()}"
    await _admin(db, f'CREATE DATABASE "{name}"')
    try:
        await _run(
            ["pg_restore", "--no-owner", "--no-privileges", "--exit-on-error",
             *_pg_args(db, name), str(dump)],
            _pg_env(db),
        )  # fmt: skip
        _, restored = await fingerprints(db.set(database=name))
        _compare(expected, restored)
    finally:
        # Not WITH (FORCE): a role that is no superuser may not end the autovacuum worker that
        # often visits a fresh copy, and the drop fails. A plain drop makes it leave by itself.
        await _admin(db, f'DROP DATABASE IF EXISTS "{name}"')


def _compare(expected: Fingerprints, actual: Fingerprints) -> None:
    diff = sorted(t for t in set(expected) | set(actual) if expected.get(t) != actual.get(t))
    if diff:
        raise BackupError(f"verification failed for tables: {', '.join(diff)}")


def read_manifest(folder: Path) -> dict[str, Any]:
    path = folder / MANIFEST
    if not path.is_file():
        raise BackupError(f"{folder} has no {MANIFEST}: not a verified backup")
    data: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    if data.get("format") != FORMAT:
        raise BackupError(f"unsupported backup format {data.get('format')!r}")
    return data


async def restore_backup(folder: Path, *, url: str | URL, store: ObjectStore | None) -> int:
    """Restore into an empty database; put back missing objects. Returns objects written."""
    manifest = read_manifest(folder)
    db = _sync_url(url)
    await check_client(db)
    _, current = await fingerprints(db)
    if current:
        raise BackupError(f"database {db.database!r} is not empty: restore needs an empty one")
    await _run(
        ["pg_restore", "--no-owner", "--no-privileges", "--exit-on-error", *_pg_args(db),
         str(folder / DUMP)],
        _pg_env(db),
    )  # fmt: skip
    _, restored = await fingerprints(db)
    _compare(manifest["tables"], restored)
    written = 0
    if store is not None and manifest.get("files_included"):
        for entry in manifest["files"]:
            key, digest = str(entry["key"]), str(entry["sha256"])
            if not await store.exists(key):
                data = _file_path(folder, key).read_bytes()
                if hashlib.sha256(data).hexdigest() != digest:
                    raise BackupError(f"backup copy of {key} is damaged")
                await store.put(key, data, str(entry["content_type"]))
                written += 1
            elif hashlib.sha256(await store.get(key)).hexdigest() != digest:
                raise BackupError(f"stored object {key} differs from the backup")
    return written


def prune(root: Path, keep: int) -> list[Path]:
    """Delete the oldest verified backups beyond `keep`; unverified leftovers too."""
    if keep < 1:
        raise ValueError("keep must be at least 1")
    folders = sorted(p for p in root.glob(f"{PREFIX}*") if p.is_dir())
    verified = [p for p in folders if (p / MANIFEST).is_file()]
    doomed = [p for p in folders if p not in verified] + verified[:-keep]
    for p in doomed:
        shutil.rmtree(p)
    return doomed
