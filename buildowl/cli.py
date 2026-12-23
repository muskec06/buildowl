"""BuildOwl command line entry point."""

from __future__ import annotations

import argparse
import asyncio
import os
import sys
import uuid
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from buildowl import __version__

_EVAL_CASES = Path(__file__).resolve().parents[1] / "evals" / "assistant" / "cases.toml"


def _migrate(args: argparse.Namespace) -> int:
    from alembic import command
    from alembic.config import Config

    from buildowl.core.config import alembic_ini

    command.upgrade(Config(str(alembic_ini())), args.revision)
    return 0


def _seed(_args: argparse.Namespace) -> int:
    from buildowl.core import audit  # noqa: F401  (register audit listener)
    from buildowl.core.db import make_engine, make_sessionmaker
    from buildowl.core.modules import load_modules
    from buildowl.core.seed import seed

    load_modules()

    async def run() -> int:
        engine = make_engine()
        try:
            async with make_sessionmaker(engine)() as session, session.begin():
                result = await seed(session)
            org, project = result.org.slug, result.project.code
            print(f"seed: org={org} project={project} created={result.created}")
        finally:
            await engine.dispose()
        return 0

    return asyncio.run(run())


def _new_module(args: argparse.Namespace) -> int:
    from pathlib import Path

    import buildowl.modules
    from buildowl.core.scaffold import create_module

    modules_dir = Path(buildowl.modules.__file__).parent
    for path in create_module(args.name, modules_dir):
        print(path)
    return 0


def _check_boundaries(_args: argparse.Namespace) -> int:
    from pathlib import Path

    from buildowl.core.boundaries import check

    violations = check(Path(__file__).resolve().parents[1])
    for v in violations:
        print(v, file=sys.stderr)
    return 1 if violations else 0


def _openapi(_args: argparse.Namespace) -> int:
    import json

    from sqlalchemy.ext.asyncio import create_async_engine

    from buildowl.app import create_app
    from buildowl.core.storage import MemoryStore

    # No database access: the schema comes from the routes only.
    engine = create_async_engine("postgresql+asyncpg://openapi@localhost/none")
    app = create_app(engine=engine, store=MemoryStore())
    print(json.dumps(app.openapi(), ensure_ascii=False, indent=1, sort_keys=True))
    return 0


def _import_xlsx(args: argparse.Namespace) -> int:
    from datetime import UTC, date, datetime
    from pathlib import Path

    from sqlalchemy import select

    from buildowl.core import audit  # noqa: F401  (register audit listener)
    from buildowl.core.context import ServiceContext
    from buildowl.core.db import make_engine, make_sessionmaker
    from buildowl.core.models import Org, Project
    from buildowl.core.modules import enabled_modules, load_modules
    from buildowl.modules.contract.xlsx_import import import_workbook
    from buildowl.modules.finance.xlsx_import import import_payments

    reg = load_modules()
    from buildowl.core.permissions import AMOUNTS_READ

    try:
        undated = date.fromisoformat(args.undated_payments) if args.undated_payments else None
    except ValueError:
        print("--undated-payments: YYYY-MM-DD", file=sys.stderr)
        return 2
    owners = ("contract", "finance")
    perms = frozenset(p.name for m in owners for p in reg.get(m).permissions) | {AMOUNTS_READ}

    async def run() -> int:
        engine = make_engine()
        try:
            async with make_sessionmaker(engine)() as session, session.begin():
                org = await session.scalar(select(Org).where(Org.slug == args.org))
                if org is None:
                    print(f"org {args.org!r} not found (run: buildowl seed)", file=sys.stderr)
                    return 1
                project = await session.scalar(
                    select(Project).where(Project.org_id == org.id, Project.code == args.project)
                )
                if project is None:
                    print(f"project {args.project!r} not found", file=sys.stderr)
                    return 1
                ctx = ServiceContext(org_id=org.id, org_permissions=perms)
                today = datetime.now(UTC).date()
                report = await import_workbook(
                    session, ctx, Path(args.path), project.id, today, approve=args.approve
                )
                lines, ok = report.lines(), report.ok
                if "finance" in await enabled_modules(session, org.id):
                    paid = await import_payments(
                        session, ctx, Path(args.path), project.id, undated, approve=args.approve
                    )
                    lines, ok = lines + paid.lines(), ok and paid.ok
                for line in lines:
                    print(line)
                if args.dry_run or not ok:
                    await session.rollback()
                    print(
                        "rolled back" + (" (dry run)" if args.dry_run else " (validation failed)")
                    )
        finally:
            await engine.dispose()
        return 0 if ok else 1

    return asyncio.run(run())


def _api(args: argparse.Namespace) -> int:
    import uvicorn

    from buildowl.core.config import secret_key

    # Every worker must accept the others' sessions: share the local random key too.
    os.environ["BUILDOWL_SECRET_KEY"] = secret_key()
    # Behind a proxy set FORWARDED_ALLOW_IPS (uvicorn reads it) to trust X-Forwarded-* headers.
    uvicorn.run(
        "buildowl.app:create_app",
        factory=True,
        host=args.host,
        port=args.port,
        workers=args.workers,
    )
    return 0


def _create_user(args: argparse.Namespace) -> int:
    import getpass
    import os

    from sqlalchemy import select

    from buildowl.core import audit  # noqa: F401  (register audit listener)
    from buildowl.core.auth.passwords import WeakPassword
    from buildowl.core.db import make_engine, make_sessionmaker
    from buildowl.core.models import Org, Project
    from buildowl.core.users import UserExists, create_user

    password = os.environ.get("BUILDOWL_NEW_PASSWORD") or getpass.getpass("Password: ")
    if "BUILDOWL_NEW_PASSWORD" not in os.environ and password != getpass.getpass("Again: "):
        print("passwords do not match", file=sys.stderr)
        return 1

    async def run() -> int:
        engine = make_engine()
        try:
            async with make_sessionmaker(engine)() as session, session.begin():
                org = await session.scalar(select(Org).where(Org.slug == args.org))
                if org is None:
                    print(f"org {args.org!r} not found (run: buildowl seed)", file=sys.stderr)
                    return 1
                project_roles: tuple[tuple[uuid.UUID, str], ...] = ()
                org_roles: tuple[str, ...] = (args.role,)
                if args.project:
                    project = await session.scalar(
                        select(Project).where(
                            Project.org_id == org.id, Project.code == args.project
                        )
                    )
                    if project is None:
                        print(f"project {args.project!r} not found", file=sys.stderr)
                        return 1
                    project_roles, org_roles = ((project.id, args.role),), ()
                user = await create_user(
                    session, org.id, email=args.email, display_name=args.name,
                    password=password, org_roles=org_roles,
                    project_roles=project_roles,
                )  # fmt: skip
                print(f"user {user.email} created ({user.id})")
        except (UserExists, WeakPassword, LookupError) as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 1
        finally:
            await engine.dispose()
        return 0

    return asyncio.run(run())


def _import_project_xml(args: argparse.Namespace) -> int:
    from pathlib import Path

    from sqlalchemy import select

    from buildowl.core import audit  # noqa: F401  (register audit listener)
    from buildowl.core.context import Conflict, ServiceContext
    from buildowl.core.db import make_engine, make_sessionmaker
    from buildowl.core.models import Org, Project
    from buildowl.core.modules import load_modules
    from buildowl.core.permissions import STRUCTURE_WRITE
    from buildowl.modules.schedule.importer import import_xml

    load_modules()
    try:
        data = Path(args.path).read_bytes()
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    async def run() -> int:
        engine = make_engine()
        try:
            async with make_sessionmaker(engine)() as session, session.begin():
                org = await session.scalar(select(Org).where(Org.slug == args.org))
                project = org and await session.scalar(
                    select(Project).where(Project.org_id == org.id, Project.code == args.project)
                )
                if org is None or project is None:
                    print("org or project not found (run: buildowl seed)", file=sys.stderr)
                    return 1
                ctx = ServiceContext(
                    org_id=org.id,
                    org_permissions=frozenset({STRUCTURE_WRITE, "schedule.read", "schedule.write"}),
                )
                result = await import_xml(session, ctx, project.id, data, dry_run=args.dry_run)
                for row in result.rows:
                    if row.action == "error":
                        print(f"error: {row.kind} {row.code}: {row.error}", file=sys.stderr)
                counts = ", ".join(f"{k}={v}" for k, v in sorted(result.counts.items()))
                print(f"{args.path}: {counts}" + (" (dry run)" if args.dry_run else ""))
                if result.cycle:
                    print("error: dependency cycle", file=sys.stderr)
        except Conflict as exc:
            print(f"error: {exc.code}: {exc}", file=sys.stderr)
            return 1
        finally:
            await engine.dispose()
        return 0

    return asyncio.run(run())


def _approval_rules(args: argparse.Namespace) -> int:
    from pathlib import Path

    from sqlalchemy import select

    from buildowl.core import approvals, audit  # noqa: F401  (register audit listener)
    from buildowl.core.approval_config import RulesFileError, parse_rules
    from buildowl.core.context import ServiceContext
    from buildowl.core.db import make_engine, make_sessionmaker
    from buildowl.core.models import Org
    from buildowl.core.modules import load_modules
    from buildowl.core.permissions import APPROVALS_MANAGE

    reg = load_modules()
    try:
        specs = parse_rules(Path(args.path).read_text(encoding="utf-8"))
    except (OSError, RulesFileError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    async def run() -> int:
        engine = make_engine()
        try:
            async with make_sessionmaker(engine)() as session, session.begin():
                org = await session.scalar(select(Org).where(Org.slug == args.org))
                if org is None:
                    print(f"org {args.org!r} not found (run: buildowl seed)", file=sys.stderr)
                    return 1
                ctx = ServiceContext(org_id=org.id, org_permissions=frozenset({APPROVALS_MANAGE}))
                for doc_type, rules in specs.items():
                    await approvals.set_rules(session, ctx, doc_type, rules, reg)
                    steps = ", ".join(
                        f"{r.sequence}:{r.role}"
                        + (f">{r.min_amount}" if r.min_amount is not None else "")
                        + (f"<={r.max_amount}" if r.max_amount is not None else "")
                        for r in rules
                    )
                    print(f"{doc_type}: {steps}")
                if args.dry_run:
                    await session.rollback()
                    print("rolled back (dry run)")
        except ValueError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 1
        finally:
            await engine.dispose()
        return 0

    return asyncio.run(run())


def _backup(args: argparse.Namespace) -> int:
    from pathlib import Path

    from buildowl.core.backup import BackupError, create_backup, prune
    from buildowl.core.config import database_url
    from buildowl.core.storage import make_store

    root = Path(args.dir)
    try:
        store = None if args.no_files else make_store()
        folder = asyncio.run(create_backup(root, url=database_url(), store=store))
    except (BackupError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(f"backup verified: {folder}")
    if args.keep:
        for old in prune(root, args.keep):
            print(f"removed {old}")
    return 0


def _ops_check(args: argparse.Namespace) -> int:
    """Exit 0 when all is well, 1 with warnings only, 2 with a critical finding (D-129)."""
    from buildowl.core import audit, mail, ops, push  # noqa: F401  (audit: flush listener)
    from buildowl.core.db import make_engine, make_sessionmaker
    from buildowl.core.modules import load_modules
    from buildowl.core.storage import make_store

    load_modules()
    mail.install()
    push.install()

    async def run() -> int:
        engine = make_engine()
        try:
            async with make_sessionmaker(engine)() as session:
                findings = await ops.check(session, make_store(), notify=args.alert)
        finally:
            await engine.dispose()
        mail.wait()
        push.wait()
        for f in findings:
            print(f"{f.severity} {f.code}" + (f" {f.subject}" if f.subject else ""))
        if not findings:
            print("ok")
            return 0
        return 2 if any(f.severity == ops.Severity.CRITICAL for f in findings) else 1

    return asyncio.run(run())


def _remind(args: argparse.Namespace) -> int:
    from buildowl.core import audit, mail, push, reminders  # noqa: F401  (audit: flush listener)
    from buildowl.core.db import make_engine, make_sessionmaker
    from buildowl.core.modules import load_modules

    load_modules()
    mail.install()
    push.install()

    async def run() -> int:
        engine = make_engine()
        try:
            async with make_sessionmaker(engine)() as session:
                count = await reminders.run(session, any_hour=args.any_hour)
        finally:
            await engine.dispose()
        mail.wait()
        push.wait()
        print(f"reminders sent: {count}")
        return 0

    return asyncio.run(run())


def _restore(args: argparse.Namespace) -> int:
    from pathlib import Path

    from buildowl.core.backup import BackupError, restore_backup
    from buildowl.core.config import database_url
    from buildowl.core.storage import make_store

    try:
        store = None if args.no_files else make_store()
        written = asyncio.run(restore_backup(Path(args.path), url=database_url(), store=store))
    except (BackupError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(f"restore verified; objects written: {written}")
    return 0


def _verify_restore(args: argparse.Namespace) -> int:
    """Exit 0 when the database is at the migration head, every referenced object is in the
    store and nothing differs from the reference (D-131); 1 otherwise."""
    from pathlib import Path

    from buildowl.core import ops, verify
    from buildowl.core.backup import BackupError
    from buildowl.core.config import database_url
    from buildowl.core.storage import make_store

    try:
        store = None if args.no_files else make_store()
        result = asyncio.run(verify.report(database_url(), store, ops.migration_head()))
        if args.against:
            verify.compare(result, Path(args.against))
        if args.compare:
            old = verify.Report.from_json(Path(args.compare).read_text(encoding="utf-8"))
            verify.compare(result, old)
    except (BackupError, OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    if args.json:
        Path(args.json).write_text(result.to_json(), encoding="utf-8")
    rows = sum(int(v[0]) for v in result.tables.values())
    print(f"revision {result.revision} (head {result.head})")
    print(f"tables {len(result.tables)}, rows {rows}")
    print(f"files {result.files}, missing {len(result.missing_files)}")
    for key, total in result.amounts.items():
        if total != "0.00":
            print(f"total {key}: {total}")
    for key in result.missing_files:
        print(f"missing file {key}")
    for line in result.mismatches:
        print(f"differs {line}")
    print("ok" if result.ok else "PROBLEMS")
    return 0 if result.ok else 1


def _assistant_eval(args: argparse.Namespace) -> int:
    """Score the assistant on evals/assistant (D-138) against fictional data that is built in
    one transaction and rolled back. Exit 1 when the pass rate is under --fail-under."""
    from buildowl import assistant_eval
    from buildowl.core import audit  # noqa: F401  (register audit listener)
    from buildowl.core.db import make_engine, make_sessionmaker
    from buildowl.modules.assistant import evaluation, providers

    cases = evaluation.load_cases(Path(args.cases))
    if args.case:
        cases = [c for c in cases if c.id in set(args.case)]
    if args.limit:
        cases = cases[: args.limit]
    real = None
    if args.provider == "claude":
        real = providers.get_provider()
        if not isinstance(real, providers.ClaudeProvider):
            print("claude provider needs BUILDOWL_ANTHROPIC_API_KEY and BUILDOWL_ANTHROPIC_MODEL",
                  file=sys.stderr)  # fmt: skip
            return 2
        print(f"{len(cases)} questions to the paid API (model {real.model})", file=sys.stderr)

    def provider_for(_case: evaluation.Case, calls: list[tuple[str, dict[str, Any]]]
                     ) -> providers.LLMProvider:  # fmt: skip
        return real if real is not None else evaluation.OracleProvider(calls)

    async def run() -> list[evaluation.Outcome]:
        engine = make_engine()
        try:
            async with make_sessionmaker(engine)() as session, session.begin():
                data = await assistant_eval.build(session)
                outcomes = await evaluation.run(
                    session, data.ctx, cases, data.refs, provider_for, project_id=data.project_id
                )
                await session.rollback()  # nothing of the evaluation stays
        finally:
            await engine.dispose()
        return outcomes

    outcomes = asyncio.run(run())
    print(evaluation.table(outcomes))
    return 0 if evaluation.summary(outcomes).score >= args.fail_under else 1


def _demo(args: argparse.Namespace) -> int:
    from sqlalchemy import select

    from buildowl import demo
    from buildowl.core import audit  # noqa: F401  (register audit listener)
    from buildowl.core.db import make_engine, make_sessionmaker
    from buildowl.core.models import Org
    from buildowl.core.modules import load_modules
    from buildowl.core.orgtime import local_today
    from buildowl.core.seed import seed
    from buildowl.core.storage import make_store

    async def run() -> int:
        engine = make_engine()
        try:
            async with make_sessionmaker(engine)() as session, session.begin():
                if args.org == "default":  # a database that was only migrated
                    load_modules()
                    await seed(session)
                org = await session.scalar(select(Org).where(Org.slug == args.org))
                if org is None:
                    print(f"org {args.org!r} not found", file=sys.stderr)
                    return 1
                today = await local_today(session, org.id)
                project = await demo.load(session, make_store(), org, today)
                print(f"demo records loaded into project {project.code} ({project.name})")
        except demo.NotEmpty as exc:
            print(f"nothing loaded: {args.org!r} is not an empty organization ({exc})",
                  file=sys.stderr)  # fmt: skip
            return 1
        finally:
            await engine.dispose()
        return 0

    return asyncio.run(run())


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="buildowl", description="BuildOwl command line")
    parser.add_argument("--version", action="version", version=f"buildowl {__version__}")
    sub = parser.add_subparsers(dest="command", metavar="<command>")

    mig = sub.add_parser("migrate", help="apply database migrations")
    mig.add_argument("revision", nargs="?", default="head", help="target revision (default: head)")
    mig.set_defaults(handler=_migrate)

    sd = sub.add_parser("seed", help="insert default org, project, roles, units and rates")
    sd.set_defaults(handler=_seed)

    dm = sub.add_parser("demo", help="fill an empty organization with a fictional project")
    dm.add_argument("--org", default="default", help="org slug (default: default)")
    dm.set_defaults(handler=_demo)

    api = sub.add_parser("api", help="run the FastAPI server")
    api.add_argument("--host", default="127.0.0.1")
    api.add_argument("--port", type=int, default=8000)
    api.add_argument(
        "--workers",
        type=int,
        default=int(os.environ.get("BUILDOWL_API_WORKERS") or 1),
        help="processes; each uses one CPU core and up to 15 database connections",
    )
    api.set_defaults(handler=_api)

    cu = sub.add_parser("create-user", help="create a user (password from prompt or env)")
    cu.add_argument("--email", required=True)
    cu.add_argument("--name", required=True)
    cu.add_argument("--role", default="admin", help="base role code (default: admin)")
    cu.add_argument("--project", help="project code: role applies to this project only")
    cu.add_argument("--org", default="default")
    cu.set_defaults(handler=_create_user)

    imp = sub.add_parser("import-xlsx", help="import the contract tracking Excel file")
    imp.add_argument("path", help="path to the .xlsx file")
    imp.add_argument("--org", default="default", help="org slug (default: default)")
    imp.add_argument("--project", default="P001", help="project code (default: P001)")
    imp.add_argument("--dry-run", action="store_true", help="validate, then roll back")
    imp.add_argument(
        "--approve", action="store_true", help="record new records as approved history"
    )
    imp.add_argument(
        "--undated-payments", metavar="YYYY-MM-DD", help="date of payment rows without a date"
    )
    imp.set_defaults(handler=_import_xlsx)

    mx = sub.add_parser("import-mpp-xml", help="import a schedule from MS Project XML")
    mx.add_argument("path", help="path to the .xml file (MS Project: Save As > XML)")
    mx.add_argument("--org", default="default", help="org slug (default: default)")
    mx.add_argument("--project", default="P001", help="project code (default: P001)")
    mx.add_argument("--dry-run", action="store_true", help="preview only, change nothing")
    mx.set_defaults(handler=_import_project_xml)

    bk = sub.add_parser("backup", help="dump database + files, verify, write manifest")
    bk.add_argument("--dir", default="backups", help="backup root (default: ./backups)")
    bk.add_argument("--keep", type=int, default=0, help="keep the newest N backups (0: all)")
    bk.add_argument("--no-files", action="store_true", help="database only (e.g. versioned S3)")
    bk.set_defaults(handler=_backup)

    oc = sub.add_parser("ops-check", help="server checks: database, store, backup, disk, errors")
    oc.add_argument("--alert", action="store_true", help="notify system watchers (once a day)")
    oc.set_defaults(handler=_ops_check)

    rm = sub.add_parser("remind", help="notify about due dates (cheques, contracts ...)")
    rm.add_argument("--any-hour", action="store_true", help="also before the morning")
    rm.set_defaults(handler=_remind)

    vr = sub.add_parser(
        "verify-restore", help="consistency report: migration, tables, files, money totals"
    )
    vr.add_argument("--against", help="backup folder to compare table fingerprints with")
    vr.add_argument("--compare", help="report of the old server (--json output) to compare with")
    vr.add_argument("--json", help="also write the report to this file")
    vr.add_argument("--no-files", action="store_true", help="skip the file store check")
    vr.set_defaults(handler=_verify_restore)
    rs = sub.add_parser("restore", help="restore a verified backup into an empty database")
    rs.add_argument("path", help="backup folder (buildowl-<stamp>)")
    rs.add_argument("--no-files", action="store_true", help="database only")
    rs.set_defaults(handler=_restore)

    ar = sub.add_parser("approval-rules", help="replace approval rules from a TOML file")
    ar.add_argument("path", help="rules file, see deploy/approval-rules.example.toml")
    ar.add_argument("--org", default="default", help="org slug (default: default)")
    ar.add_argument("--dry-run", action="store_true", help="validate, then roll back")
    ar.set_defaults(handler=_approval_rules)

    ev = sub.add_parser("assistant-eval", help="score the assistant on the evaluation set")
    ev.add_argument("--provider", choices=("fake", "claude"), default="fake",
                    help="fake: oracle without a model (default); claude: paid API")  # fmt: skip
    ev.add_argument("--cases", default=str(_EVAL_CASES), help="cases file (TOML)")
    ev.add_argument("--case", action="append", help="run only this case id (repeatable)")
    ev.add_argument("--limit", type=int, default=0, help="run the first N cases")
    ev.add_argument("--fail-under", type=float, default=1.0,
                    help="minimum pass rate, 0..1 (default 1.0)")  # fmt: skip
    ev.set_defaults(handler=_assistant_eval)

    oas = sub.add_parser("openapi", help="print the OpenAPI schema (for the web client)")
    oas.set_defaults(handler=_openapi)

    new = sub.add_parser("new-module", help="generate a module skeleton")
    new.add_argument("name", help="module name, e.g. finance")
    new.set_defaults(handler=_new_module)

    chk = sub.add_parser("check-boundaries", help="report imports that cross module boundaries")
    chk.set_defaults(handler=_check_boundaries)

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    handler = getattr(args, "handler", None)
    if handler is None:
        parser.print_help()
        return 0
    return int(handler(args))


if __name__ == "__main__":
    raise SystemExit(main())
