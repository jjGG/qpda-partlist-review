"""Tests for the zip of a review round."""

from __future__ import annotations

import json
import shutil
import zipfile
from datetime import UTC, datetime
from typing import TYPE_CHECKING

import pytest

from qpda_partlist_review.errors import QpdaError
from qpda_partlist_review.snapshot import write_snapshot
from support import ALPHA_RUN, BETA_RUN, CODEX_RUN

pytestmark = pytest.mark.usefixtures("verified")

if TYPE_CHECKING:
    from pathlib import Path

NOW = datetime(2026, 12, 10, 17, 0, tzinfo=UTC)


@pytest.fixture(autouse=True)
def pi_agent(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Configure one local model provider at ``gpu-host.example.org``."""
    agent = tmp_path / "pi-agent"
    agent.mkdir()
    providers = {"local": {"baseUrl": "http://gpu-host.example.org:8000/v1"}}
    (agent / "models.json").write_text(json.dumps({"providers": providers}), encoding="utf-8")
    monkeypatch.setenv("PI_CODING_AGENT_DIR", str(agent))


def test_snapshot_holds_the_compared_tools_reviews_and_the_export(
    repo: Path, tmp_path: Path
) -> None:
    shutil.copytree(repo / "reviews/beta", repo / "reviews/gamma")
    for report in (repo / "reviews/gamma").rglob("report.md"):
        report.write_text(
            report.read_text(encoding="utf-8").replace("tool: beta", "tool: gamma"),
            encoding="utf-8",
        )
    (repo / "tools/archived").mkdir()
    entry = (
        (repo / "tools/beta.yaml").read_text(encoding="utf-8").replace("tool: beta", "tool: gamma")
    )
    (repo / "tools/archived/gamma.yaml").write_text(entry, encoding="utf-8")
    path = write_snapshot(repo, tmp_path / "out", now=NOW)
    assert path == tmp_path / "out" / "qpdac-reviews-2026-12-10.zip"
    with zipfile.ZipFile(path) as archive:
        names = set(archive.namelist())
        readme = archive.read("README.md").decode("utf-8")
        export = json.loads(archive.read("qpdac.json"))
    for run in (ALPHA_RUN, BETA_RUN, CODEX_RUN):
        for name in ("report.md", "prompt.md", "session.jsonl"):
            assert f"{run.as_posix()}/{name}" in names
    assert {
        "reviews/round.json",
        "config/sets.tsv",
        "config/set_tools.tsv",
        "config/set_chapters.tsv",
    } <= names
    assert export["sets"][0]["id"] == "qpda"
    assert not any(name.startswith("reviews/gamma/") for name in names)
    assert export["build"]["generated"] == "2026-12-10T17:00:00Z"
    assert "# QPDAC review round 2026-12-10" in readme
    assert "- Tools: alpha, beta" in readme
    assert "CC-BY 4.0" in readme


def test_a_run_without_its_session_stops_the_snapshot(repo: Path, tmp_path: Path) -> None:
    (repo / BETA_RUN / "session.jsonl").unlink()
    with pytest.raises(QpdaError, match=f"runs without session.jsonl: {BETA_RUN.as_posix()}"):
        write_snapshot(repo, tmp_path / "out", now=NOW)
    assert not (tmp_path / "out").exists()


@pytest.mark.parametrize("host", ["fgcz-c-999.example.org", "gpu-host.example.org"])
def test_a_local_model_host_stops_the_snapshot(repo: Path, tmp_path: Path, host: str) -> None:
    with (repo / ALPHA_RUN / "session.jsonl").open("a", encoding="utf-8") as session:
        session.write(json.dumps({"errorMessage": f"Timed out at {host}:8000"}) + "\n")
    with pytest.raises(
        QpdaError, match=rf"local model host: {ALPHA_RUN.as_posix()}/session\.jsonl"
    ):
        write_snapshot(repo, tmp_path / "out", now=NOW)
    assert not (tmp_path / "out").exists()
