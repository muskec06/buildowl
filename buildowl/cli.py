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
    from buildowl.core.seed import seed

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
    imp.set_defaults(handler=_not_implemented("faz-0/06-excel-ice-aktarma"))

    new = sub.add_parser("new-module", help="generate a module skeleton")
    new.add_argument("name", help="module name, e.g. finance")
    new.set_defaults(handler=_not_implemented("faz-0/04-modul-kaydi"))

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
