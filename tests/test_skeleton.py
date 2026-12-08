import importlib

import pytest

from buildowl import __version__
from buildowl.cli import NOT_IMPLEMENTED, main


@pytest.mark.parametrize(
    "name", ["buildowl.core", "buildowl.calc", "buildowl.modules", "buildowl.cli"]
)
def test_packages_import(name: str) -> None:
    assert importlib.import_module(name)


def test_cli_without_command_prints_help(capsys: pytest.CaptureFixture[str]) -> None:
    assert main([]) == 0
    assert "buildowl" in capsys.readouterr().out


def test_cli_version(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exc:
        main(["--version"])
    assert exc.value.code == 0
    assert __version__ in capsys.readouterr().out


@pytest.mark.parametrize("argv", [["api"], ["import-xlsx", "x.xlsx"], ["new-module", "finance"]])
def test_placeholder_commands(argv: list[str]) -> None:
    assert main(argv) == NOT_IMPLEMENTED
