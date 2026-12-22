"""deploy/upgrade.sh against a fake `docker`: the order of steps and the rollback path."""

from __future__ import annotations

import os
import shutil
import stat
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]

# Logs "<BUILDOWL_VERSION> <args>" per call; FAIL=<word> makes the call containing it fail.
FAKE_DOCKER = r"""#!/usr/bin/env bash
echo "${BUILDOWL_VERSION:-} $*" >> "$LOG"
args=" $* "
if [ -n "${FAIL:-}" ] && [[ "$args" == *" $FAIL "* ]]; then exit 1; fi
if [[ "$args" == *" buildowl backup "* ]]; then
  echo "backup verified: /backups/buildowl-20261209T000000Z"
fi
if [[ "$args" == *" exec -T api python "* ]]; then
  echo "${HEALTH:-$BUILDOWL_VERSION}"
fi
exit 0
"""


def run(tmp_path: Path, version: str, **env: str) -> tuple[int, list[str], str]:
    deploy = tmp_path / "deploy"
    deploy.mkdir()
    shutil.copy(ROOT / "deploy" / "upgrade.sh", deploy / "upgrade.sh")
    (deploy / ".env").write_text("BUILDOWL_SITE=:80\nBUILDOWL_VERSION=1.0.0\n")
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    docker = bin_dir / "docker"
    docker.write_text(FAKE_DOCKER)
    docker.chmod(docker.stat().st_mode | stat.S_IEXEC)
    log = tmp_path / "docker.log"
    log.touch()
    full_env = {**os.environ, "PATH": f"{bin_dir}:{os.environ['PATH']}", "LOG": str(log), **env}
    full_env.pop("BUILDOWL_VERSION", None)
    proc = subprocess.run(
        ["bash", str(deploy / "upgrade.sh"), version],
        env=full_env, capture_output=True, text=True, check=False,
    )  # fmt: skip
    env_version = [
        line for line in (deploy / ".env").read_text().splitlines()
        if line.startswith("BUILDOWL_VERSION=")
    ]  # fmt: skip
    assert len(env_version) == 1
    return proc.returncode, log.read_text().splitlines(), env_version[0].split("=", 1)[1]


def index(calls: list[str], needle: str) -> int:
    return next(i for i, c in enumerate(calls) if needle in c)


def test_upgrade_backs_up_with_old_image_then_migrates_new(tmp_path: Path) -> None:
    code, calls, version = run(tmp_path, "1.1.0")
    assert code == 0 and version == "1.1.0"
    assert calls[0].startswith("1.1.0 compose -f compose.yml build api web")
    backup = index(calls, "buildowl backup")
    assert calls[backup].startswith("1.0.0 ")
    assert index(calls, "stop web backup ops api") < backup < index(calls, "buildowl migrate")
    assert calls[index(calls, "buildowl migrate")].startswith("1.1.0 ")
    assert index(calls, "buildowl migrate") < index(calls, "buildowl seed")
    assert calls[index(calls, "buildowl seed")].startswith("1.1.0 ")
    assert not any("restore" in c or "DROP DATABASE" in c for c in calls)


@pytest.mark.parametrize(("fail", "health"), [("buildowl migrate", ""), ("", "1.0.0")])
def test_failure_restores_backup_into_fresh_db_and_old_image(
    tmp_path: Path, fail: str, health: str
) -> None:
    env = {"FAIL": fail} if fail else {"HEALTH": health}
    code, calls, version = run(tmp_path, "1.1.0", **env)
    assert code == 1 and version == "1.0.0"
    drop, restore = index(calls, "DROP DATABASE"), index(calls, "buildowl restore")
    assert drop < restore
    assert calls[restore].startswith("1.0.0 ")
    assert calls[restore].endswith("/backups/buildowl-20261209T000000Z")
    assert calls[-1].startswith("1.0.0 ")  # health of the restored version


def test_failed_backup_changes_nothing(tmp_path: Path) -> None:
    code, calls, version = run(tmp_path, "1.1.0", FAIL="buildowl backup")
    assert code == 1 and version == "1.0.0"
    assert not any("migrate" in c or "restore" in c for c in calls)
    assert calls[-1].startswith("1.0.0 compose -f compose.yml up -d")


@pytest.mark.parametrize("bad", ["", "1.0;rm", "../x", "-v"])
def test_rejects_bad_version(tmp_path: Path, bad: str) -> None:
    code, calls, _ = run(tmp_path, bad)
    assert code == 2 and calls == []


def test_same_version_is_a_no_op(tmp_path: Path) -> None:
    code, calls, _ = run(tmp_path, "1.0.0")
    assert code == 0 and calls == []
