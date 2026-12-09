"""BuildOwl command line entry point. Commands are placeholders until their phase step."""

from __future__ import annotations

import argparse
import asyncio
import sys
from collections.abc import Sequence

from buildowl import __version__

NOT_IMPLEMENTED = 2


def _not_implemented(step: str):
    def handler(_args: argparse.Namespace) -> int:
        print(f"not implemented yet (planned in {step})", file=sys.stderr)
        return NOT_IMPLEMENTED

    return handler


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


def _import_xlsx(args: argparse.Namespace) -> int:
    from datetime import UTC, datetime
    from pathlib import Path

    from sqlalchemy import select

    from buildowl.core import audit  # noqa: F401  (register audit listener)
    from buildowl.core.context import ServiceContext
    from buildowl.core.db import make_engine, make_sessionmaker
    from buildowl.core.models import Org, Project
    from buildowl.core.modules import load_modules
    from buildowl.modules.contract.xlsx_import import import_workbook

    reg = load_modules()
    perms = frozenset(p.name for p in reg.get("contract").permissions)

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
                report = await import_workbook(session, ctx, Path(args.path), project.id, today)
                for line in report.lines():
                    print(line)
                if args.dry_run or not report.ok:
                    await session.rollback()
                    print(
                        "rolled back" + (" (dry run)" if args.dry_run else " (validation failed)")
                    )
        finally:
            await engine.dispose()
        return 0 if report.ok else 1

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

    api = sub.add_parser("api", help="run the FastAPI server")
    api.set_defaults(handler=_not_implemented("faz-1"))

    imp = sub.add_parser("import-xlsx", help="import the contract tracking Excel file")
    imp.add_argument("path", help="path to the .xlsx file")
    imp.add_argument("--org", default="default", help="org slug (default: default)")
    imp.add_argument("--project", default="P001", help="project code (default: P001)")
    imp.add_argument("--dry-run", action="store_true", help="validate, then roll back")
    imp.set_defaults(handler=_import_xlsx)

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
