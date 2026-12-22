"""Installation package guards: company data and secrets never reach an image or git."""

from __future__ import annotations

import os
import re
from pathlib import Path

import pytest

from buildowl import __version__

ROOT = Path(__file__).resolve().parents[1]


def test_dockerignore_keeps_data_out_of_images() -> None:
    lines = set((ROOT / ".dockerignore").read_text(encoding="utf-8").split())
    assert {"examples/", "data/", "backups/", ".env", "*.env"} <= lines


def test_env_example_has_no_values_for_secrets() -> None:
    env = (ROOT / "deploy" / ".env.example").read_text(encoding="utf-8")
    for key in ("BUILDOWL_SECRET_KEY", "BUILDOWL_DB_PASSWORD"):
        assert re.search(rf"^{key}=$", env, re.M), key


def test_compose_variables_are_documented() -> None:
    compose = (ROOT / "deploy" / "compose.yml").read_text(encoding="utf-8")
    env = (ROOT / "deploy" / ".env.example").read_text(encoding="utf-8")
    used = set(re.findall(r"\$\{((?:BUILDOWL|AWS)_[A-Z0-9_]+)", compose))
    documented = set(re.findall(r"^((?:BUILDOWL|AWS)_[A-Z0-9_]+)=", env, re.M))
    assert used <= documented, used - documented


def test_every_service_that_opens_the_store_gets_its_credentials() -> None:
    compose = (ROOT / "deploy" / "compose.yml").read_text(encoding="utf-8")
    stores = compose.count("BUILDOWL_STORAGE: ")
    assert stores == 3
    for key in ("BUILDOWL_S3_BUCKET", "AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY"):
        assert compose.count(f"      {key}: ") == stores, key


def test_health_reports_image_version(monkeypatch: pytest.MonkeyPatch) -> None:
    from buildowl.core import config

    monkeypatch.setenv("BUILDOWL_VERSION", "1.2.3")
    assert config.version() == "1.2.3"
    monkeypatch.delenv("BUILDOWL_VERSION")
    assert config.version() == __version__


def test_api_workers_share_one_session_key(monkeypatch: pytest.MonkeyPatch) -> None:
    """Without a configured key each process made its own and refused the others' sessions."""
    import uvicorn

    from buildowl.cli import main

    seen: dict[str, object] = {}

    def run(*_args: object, **kwargs: object) -> None:
        seen.update(kwargs, key=os.environ["BUILDOWL_SECRET_KEY"])

    monkeypatch.setattr(uvicorn, "run", run)
    monkeypatch.setenv("BUILDOWL_SECRET_KEY", "")
    monkeypatch.setenv("BUILDOWL_API_WORKERS", "3")
    assert main(["api"]) == 0
    assert seen["workers"] == 3 and len(str(seen["key"])) >= 32
