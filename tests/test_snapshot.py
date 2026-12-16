"""Tests for the zip of a review round."""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import zipfile
from datetime import UTC, datetime
from typing import TYPE_CHECKING

import pytest

from qpda_partlist_review.assemble import load_comparison
from qpda_partlist_review.check import verify_shared
from qpda_partlist_review.errors import QpdaError
from qpda_partlist_review.export import export_data
from qpda_partlist_review.publish import publish_site
from qpda_partlist_review.site import stage_site
from qpda_partlist_review.snapshot import archive_export, write_snapshot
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
    (repo / ALPHA_RUN / "private.txt").write_text("Private notes", encoding="utf-8")
    path = write_snapshot(repo, tmp_path / "out", now=NOW)
    assert path.parent == tmp_path / "out"
    assert re.fullmatch(r"qpdac-reviews-20261210T170000Z-[0-9a-f]{16}\.zip", path.name)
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
    assert not any(name.endswith("private.txt") for name in names)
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


def _share(folder: Path, *, supplementary: bool = False) -> None:
    (folder / "session.jsonl").unlink()
    hashes = {
        name: hashlib.sha256((folder / name).read_bytes()).hexdigest()
        for name in ("report.md", "prompt.md", "run.json")
    }
    record = {"files": hashes, "supplementary": supplementary}
    (folder / "shared.json").write_text(json.dumps(record))


def test_shared_reports_keep_original_files_and_supplements_out_of_scores(
    repo: Path, tmp_path: Path
) -> None:
    _share(repo / CODEX_RUN)
    _share(repo / BETA_RUN, supplementary=True)
    comparison = load_comparison(repo)
    assert [run.path.parent for run in comparison.runs] == [ALPHA_RUN, CODEX_RUN]
    assert [run.path.parent for run in comparison.supplementary] == [BETA_RUN]
    assert not comparison.issues
    staged = stage_site(repo)
    assert "without a session" in (staged / CODEX_RUN / "report.md").read_text()
    assert "excluded from scores" in (staged / BETA_RUN / "report.md").read_text()
    (repo / "docs/site").mkdir()
    (repo / "docs/site/index.html").write_text("Guides")
    site = publish_site(repo, tmp_path / "published")
    (entry,) = json.loads((site / "rounds/versions.json").read_text())
    assert entry["reviews"] == 2
    assert entry["supplementary"][0]["report"] == f"{BETA_RUN}/report.md"
    with zipfile.ZipFile(write_snapshot(repo, tmp_path / "archive", NOW)) as archive:
        data = json.loads(archive.read("qpdac.json"))
        assert {score["tool"] for score in data["scores"]} == {"alpha"}
        for folder in (BETA_RUN, CODEX_RUN):
            assert f"{folder}/session.jsonl" not in archive.namelist()
            for name in ("report.md", "prompt.md", "run.json", "shared.json"):
                assert archive.read(f"{folder}/{name}") == (repo / folder / name).read_bytes()


def test_shared_reviews_still_require_the_recorded_check_pinned_prompt_and_files(
    repo: Path,
) -> None:
    folder = repo / CODEX_RUN
    _share(folder)
    prompt = (folder / "prompt.md").read_text()
    for expected, status in ((prompt, "failed"), ("another prompt", "passed")):
        with pytest.raises(QpdaError, match="pinned prompt"):
            verify_shared(folder, expected, status)
    (folder / "prompt.md").write_text("changed")
    (issue,) = load_comparison(repo).issues
    assert "changed shared file" in issue.reason
    (folder / "prompt.md").unlink()
    with pytest.raises(QpdaError, match="Missing or changed"):
        verify_shared(folder, prompt, "passed")


@pytest.mark.parametrize("host", ["fgcz-c-999.example.org", "gpu-host.example.org"])
def test_a_local_model_host_stops_the_snapshot(repo: Path, tmp_path: Path, host: str) -> None:
    with (repo / ALPHA_RUN / "session.jsonl").open("a", encoding="utf-8") as session:
        session.write(json.dumps({"errorMessage": f"Timed out at {host}:8000"}) + "\n")
    with pytest.raises(
        QpdaError, match=rf"local model host: {ALPHA_RUN.as_posix()}/session\.jsonl"
    ):
        write_snapshot(repo, tmp_path / "out", now=NOW)
    assert not (tmp_path / "out").exists()


def test_snapshot_is_immutable_and_only_changes_with_the_data(repo: Path, tmp_path: Path) -> None:
    folder = tmp_path / "published"
    first = write_snapshot(repo, folder, now=NOW)
    original = first.read_bytes()
    (repo / "docs").mkdir()
    (repo / "docs" / "viewer.md").write_text("New viewer", encoding="utf-8")
    assert write_snapshot(repo, folder, now=NOW.replace(hour=18)) == first
    assert first.read_bytes() == original
    with (repo / ALPHA_RUN / "session.jsonl").open("a", encoding="utf-8") as stream:
        stream.write("{}\n")
    second = write_snapshot(repo, folder, now=NOW)
    assert second != first
    assert first.read_bytes() == original
    assert set(folder.glob("*.zip")) == {first, second}
    with zipfile.ZipFile(second) as archive:
        assert archive.read(f"{ALPHA_RUN.as_posix()}/session.jsonl").endswith(b"{}\n")
        assert not any(
            name.startswith(("docs/", "assets/", "site/")) for name in archive.namelist()
        )


def test_missing_published_prompt_stops_archiving(repo: Path, tmp_path: Path) -> None:
    data = export_data(repo, NOW)
    (repo / ALPHA_RUN / "prompt.md").unlink()
    with pytest.raises(QpdaError, match=r"missing review evidence: .*prompt.md"):
        archive_export(repo, tmp_path / "out", data)
    assert not (tmp_path / "out").exists()
