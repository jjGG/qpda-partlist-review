"""Tests for publishing the built site."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from qpda_partlist_review.deploy import (
    chmod_command,
    deploy,
    parse_target,
    rsync_command,
    run_command,
)
from qpda_partlist_review.errors import QpdaError

if TYPE_CHECKING:
    from pathlib import Path

TARGET = "user@web-host.example.org:/srv/www/site/"


def _built(root: Path) -> Path:
    site = root / "build" / "site"
    site.mkdir(parents=True)
    (site / "index.html").write_text("<html></html>", encoding="utf-8")
    return root


def test_parse_target() -> None:
    assert parse_target(TARGET) == ("user", "web-host.example.org", "/srv/www/site")


@pytest.mark.parametrize(
    ("target", "message"),
    [
        ("web-host.example.org:/srv/www/site/", "must have the form <user>@<host>:/<path>/"),
        ("user@web-host.example.org", "must have the form"),
        ("user@web-host.example.org:srv/www/site", "must have the form"),
        ("user@web-host.example.org:/srv/www/", "must have at least 3 folders"),
    ],
)
def test_invalid_target_is_rejected(target: str, message: str) -> None:
    with pytest.raises(QpdaError, match=message):
        parse_target(target)


def test_commands(tmp_path: Path) -> None:
    site = tmp_path / "docs" / "site"
    assert rsync_command(site, TARGET) == [
        "rsync",
        "-a",
        "--delete",
        f"{site}/",
        "user@web-host.example.org:/srv/www/site/",
    ]
    assert chmod_command(TARGET) == [
        "ssh",
        "-l",
        "user",
        "web-host.example.org",
        "chmod",
        "-R",
        "u=rwX,go=rX",
        "/srv/www/site",
    ]


def test_deploy_runs_rsync_then_chmod(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("QPDA_DEPLOY_TARGET", TARGET)
    ran: list[list[str]] = []

    def runner(command: list[str]) -> int:
        ran.append(command)
        return 0

    commands = deploy(_built(tmp_path), runner=runner)
    assert [command[0] for command in ran] == ["rsync", "ssh"]
    assert ran[0][-2] == f"{tmp_path}/build/site/"
    assert commands == ran


def test_deploy_needs_a_target_and_a_built_site(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("QPDA_DEPLOY_TARGET", raising=False)
    with pytest.raises(QpdaError, match="no deploy target; set QPDA_DEPLOY_TARGET"):
        deploy(tmp_path)
    with pytest.raises(QpdaError, match=r"index\.html: file not found; run make docs first"):
        deploy(tmp_path, TARGET)


def test_deploy_stops_at_a_failing_command(tmp_path: Path) -> None:
    ran: list[str] = []

    def runner(command: list[str]) -> int:
        ran.append(command[0])
        return 23

    with pytest.raises(QpdaError, match=r"rsync .* exited with status 23"):
        deploy(_built(tmp_path), TARGET, runner=runner)
    assert ran == ["rsync"]


def test_run_command(tmp_path: Path) -> None:
    assert run_command(["true"]) == 0
    assert run_command(["false"]) == 1
    with pytest.raises(QpdaError, match="no-such-program-qpda: not found on PATH"):
        run_command(["no-such-program-qpda"])
