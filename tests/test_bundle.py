"""The CI viewer artifact is self-contained and built without a checkout."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING
from zipfile import ZipFile

import pytest

from qpda_partlist_review.bundle import build_viewer, sha256
from qpda_partlist_review.cli import main
from qpda_partlist_review.directory import WEB_FORMATS
from qpda_partlist_review.errors import QpdaError
from qpda_partlist_review.export import EXPORT_FORMAT

if TYPE_CHECKING:
    from pathlib import Path


def test_viewer_artifact(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.chdir(tmp_path)
    commit = "a" * 40
    artifact = tmp_path / "viewer.zip"
    assert main(["build-viewer", str(artifact), "--commit", commit]) == 0
    assert capsys.readouterr().out.strip() == sha256(artifact)
    assert build_viewer(tmp_path / "again.zip", commit) == sha256(artifact)
    with ZipFile(artifact) as archive:
        manifest = json.loads(archive.read("viewer.json"))
        assert manifest["commit"] == commit
        assert manifest["formats"] == list(WEB_FORMATS) == [10, EXPORT_FORMAT]
        assert b"data-viewer=" in archive.read("index.html")
        assert set(archive.namelist()) == {"viewer.json", *manifest["files"]}
        assert not any(name.startswith("sets/") for name in archive.namelist())
    with pytest.raises(QpdaError, match="commit SHA"):
        build_viewer(artifact, "main")
