"""Installation package guards: company data and secrets never reach an image or git."""

from __future__ import annotations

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
