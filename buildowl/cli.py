"""BuildOwl command line entry point. Commands are placeholders until their phase step."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence

from buildowl import __version__

NOT_IMPLEMENTED = 2


def _not_implemented(step: str):
    def handler(_args: argparse.Namespace) -> int:
        print(f"not implemented yet (planned in {step})", file=sys.stderr)
        return NOT_IMPLEMENTED

    return handler


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="buildowl", description="BuildOwl command line")
    parser.add_argument("--version", action="version", version=f"buildowl {__version__}")
    sub = parser.add_subparsers(dest="command", metavar="<command>")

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
