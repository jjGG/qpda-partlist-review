"""Exercise independent activation, legacy links and rollback on a real filesystem."""

from __future__ import annotations

import json
import shutil
from typing import TYPE_CHECKING
from zipfile import ZipFile

import pytest

from qpda_partlist_review.bundle import build_viewer, checksums, sha256
from qpda_partlist_review.catalog import read_object, versions, write_json
from qpda_partlist_review.cli import main
from qpda_partlist_review.deploy import install_viewer, publish_result, seed_results
from qpda_partlist_review.directory import CATALOG
from qpda_partlist_review.errors import QpdaError

if TYPE_CHECKING:
    from pathlib import Path

FIRST = "a" * 40
SECOND = "b" * 40
HISTORIES = {
    "qpda": ("20261216T073628Z-d9e01f2e9ea84dac", "20261217T081840Z-d1c1f86a543b618e"),
    "data_import": ("20261216T073654Z-8318ee3fe6947b54", "20261217T081907Z-541a6d264ace7bc3"),
    "ropensci_stats": ("20261217T082035Z-a5d5b9350cd2e793",),
}


def _add(folder: Path, name: str, tag: str, version: int = 10) -> None:
    data = {"sets": [{"id": name, "title": name}], "reviews": [], "format": version, "tag": tag}
    export = folder / "data/qpdac.json"
    write_json(export, data)
    (folder / "docs").mkdir(exist_ok=True)
    (folder / "docs/index.html").write_text(tag)
    (folder / "rounds").mkdir(exist_ok=True)
    listing = folder / "rounds/versions.json"
    rows = versions(folder) if listing.exists() else []
    for row in rows:
        row["current"] = False
    path = folder / "rounds" / f"qpdac-reviews-{tag}.zip"
    with ZipFile(path, "w") as archive:
        archive.write(export, "qpdac.json")
    document = path.with_suffix(".json")
    shutil.copyfile(export, document)
    rows.append(
        {
            "zip": path.name,
            "json": document.name,
            "current": True,
            "release": len(rows) + 1,
            "sha256": sha256(path),
        }
    )
    write_json(listing, rows[::-1])


@pytest.fixture
def legacy(tmp_path: Path) -> Path:
    site = tmp_path / "old"
    (site / "assets").mkdir(parents=True)
    (site / "assets/old.js").write_text("cached")
    for name, history in HISTORIES.items():
        for tag in history:
            _add(site / "sets" / name, name, tag)
    (site / "index.html").write_text('<qpdac-app data-sets="qpda data_import ropensci_stats">')
    return site


@pytest.fixture
def managed(legacy: Path, tmp_path: Path) -> Path:
    site = tmp_path / "managed"
    assert main(["seed-results", str(site), str(legacy)]) == 0
    artifact = tmp_path / "first.zip"
    digest = build_viewer(artifact, FIRST)
    assert (
        main(
            [
                "install-viewer",
                str(site),
                str(artifact),
                "--commit",
                FIRST,
                "--sha256",
                digest,
                "--base",
                "none",
            ]
        )
        == 0
    )
    return site


def _generation(site: Path) -> str:
    return (site / "sets/current").readlink().name


def _append(site: Path, target: Path, tag: str, version: int = 10) -> None:
    shutil.copytree(site / "sets/qpda", target, dirs_exist_ok=True)
    _add(target, "qpda", tag, version)


def test_viewer_during_publication_and_independent_rollbacks(managed: Path, legacy: Path) -> None:
    assert (managed / "assets/old.js").read_text() == "cached"
    initial = _generation(managed)
    other = (managed / "sets/data_import").resolve()
    original = checksums(legacy / "sets")
    live = managed / "sets/qpda"
    before = checksums(managed / "results")
    artifact = managed.parent / "second.zip"
    digest = build_viewer(artifact, SECOND)

    def build(target: Path, history: Path) -> None:
        assert len((history / "releases.txt").read_text().splitlines()) == 2
        install_viewer(managed, artifact, SECOND, digest, FIRST)
        assert checksums(managed / "results") == before
        assert _generation(managed) == initial
        _append(managed, target, "next")

    newer = publish_result(managed, "qpda", initial, build)
    assert read_object(managed / "viewer.json")["commit"] == SECOND
    assert versions(live)[-1]["release"] == 3
    first = managed.parent / "first.zip"
    install_viewer(managed, first, FIRST, sha256(first), SECOND)
    assert _generation(managed) == newer
    assert read_object(managed / "viewer.json")["commit"] == FIRST
    assert publish_result(managed, "qpda", newer, initial) != initial
    assert len(versions(live)) == 3
    assert versions(live)[1]["current"] is True
    assert (live / "docs/index.html").read_text() == HISTORIES["qpda"][-1]
    assert other == (managed / "sets/data_import").resolve()
    assert (live / "rounds/qpdac-reviews-next.zip").is_file()
    assert checksums(legacy / "sets") == original
    for name, digest in original.items():
        if name.endswith(".zip") or (name.endswith(".json") and "versions" not in name):
            assert sha256(managed / "sets" / name) == digest


def test_racing_results_and_interrupted_staging(managed: Path) -> None:
    start = _generation(managed)

    def interrupt(target: Path, history: Path) -> None:
        (target / "partial").touch()
        raise InterruptedError

    with pytest.raises(InterruptedError):
        publish_result(managed, "qpda", start, interrupt)
    assert _generation(managed) == start

    def race(target: Path, history: Path) -> None:
        _append(managed, target, "lost")
        publish_result(managed, "qpda", start, lambda dest, h: _append(managed, dest, "won"))

    with pytest.raises(QpdaError, match="Stale"):
        publish_result(managed, "qpda", start, race)
    assert _generation(managed) != start
    assert (managed / "sets/qpda/docs/index.html").read_text() == "won"
    with pytest.raises(QpdaError, match="Stale"):
        publish_result(managed, "qpda", start, interrupt)


def test_incompatible_or_conflicting_results(managed: Path) -> None:
    start = _generation(managed)
    with pytest.raises(QpdaError, match="unpublished"):
        publish_result(managed, "unknown", start, start)
    with pytest.raises(QpdaError, match="Unsupported export"):
        publish_result(managed, "qpda", start, lambda t, h: _append(managed, t, "bad", 999))
    with pytest.raises(QpdaError, match="Cannot replace"):
        publish_result(managed, "qpda", start, lambda t, h: _add(t, "qpda", "collision"))
    assert _generation(managed) == start
    new = publish_result(managed, "other", start, lambda t, h: _add(t, "other", "one"))
    assert (managed / "sets/other/docs/index.html").read_text() == "one"
    assert new != start
    (managed / "sets/qpda/docs/index.html").unlink()
    with pytest.raises(QpdaError, match="checksum"):
        publish_result(managed, "qpda", new, start)


def test_bad_artifact_preserves_current(managed: Path) -> None:
    artifact = managed.parent / "second.zip"
    digest = build_viewer(artifact, SECOND)
    with pytest.raises(QpdaError, match="checksum"):
        install_viewer(managed, artifact, SECOND, "bad", FIRST)
    with pytest.raises(QpdaError, match="payload"):
        install_viewer(managed, artifact, FIRST, digest, FIRST)
    with pytest.raises(QpdaError, match="Stale"):
        install_viewer(managed, artifact, SECOND, digest, "none")
    with ZipFile(artifact, "a") as archive:
        archive.writestr("../escape", b"")
    with pytest.raises(QpdaError, match="Unexpected viewer file"):
        install_viewer(managed, artifact, SECOND, sha256(artifact), FIRST)
    assert (managed / "ui/current").readlink().name == FIRST
    assert not (managed / "ui/escape").exists()


def test_seed_rejects_changed_zip(legacy: Path) -> None:
    next((legacy / "sets/qpda/rounds").glob("*.zip")).write_bytes(b"changed")
    site = legacy.parent / "new"
    with pytest.raises(QpdaError, match="checksum mismatch"):
        seed_results(site, legacy)
    assert not (site / CATALOG).exists()


def test_viewer_rejects_unsupported_catalog(managed: Path) -> None:
    index = read_object(managed / CATALOG)
    index["format"] = 999
    write_json(managed / CATALOG, index)
    artifact = managed.parent / "second.zip"
    with pytest.raises(QpdaError, match="Unsupported catalog"):
        install_viewer(managed, artifact, SECOND, build_viewer(artifact, SECOND), FIRST)
    assert json.loads((managed / "viewer.json").read_bytes())["commit"] == FIRST
