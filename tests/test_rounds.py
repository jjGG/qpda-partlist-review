"""Round creation, frozen rosters, offline pin reuse and split-host sync."""

from __future__ import annotations

import shutil
from dataclasses import replace
from typing import TYPE_CHECKING

import pytest

from qpda_partlist_review.assemble import load_comparison
from qpda_partlist_review.cli import main
from qpda_partlist_review.errors import QpdaError
from qpda_partlist_review.rounds import (
    ROUND,
    Round,
    load_round,
    merge_rounds,
    prepare_round,
    record_pins,
    sync_round,
)
from support import ALPHA_RUN, CODEX_RUN, make_executable, replace_in

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.usefixtures("verified")
def test_round_can_freeze_a_subset_and_reuse_pins_without_clones(repo: Path) -> None:
    (repo / ROUND).unlink()
    assert main(["--root", str(repo), "prepare-round", CODEX_RUN.name]) == 0
    manifest = load_round(repo)
    assert [label for label, r in manifest.reviewers.items() if r.primary] == [CODEX_RUN.name]
    assert manifest.reviewers[CODEX_RUN.name].adversary == ALPHA_RUN.name
    assert len(manifest.pins) == 6
    shutil.rmtree(repo / "clones")
    prepare_round(repo)
    assert load_round(repo) == manifest
    assert any("outside the primary roster" in i.reason for i in load_comparison(repo).issues)
    with pytest.raises(QpdaError, match="reviewer assignments conflict"):
        prepare_round(repo, (ALPHA_RUN.name,))
    with pytest.raises(QpdaError, match="unknown or empty"):
        prepare_round(repo, ("unknown",))
    assert load_round(repo) == manifest


def test_unknown_adversary_cannot_enter_the_manifest(repo: Path) -> None:
    prepare_round(repo)
    replace_in(repo / ROUND, '"adversary": "', '"adversary": "unknown-')
    with pytest.raises(QpdaError, match="invalid reviewer assignments"):
        load_round(repo)


def test_merge_checks_commit_and_tag_consistency(repo: Path) -> None:
    prepare_round(repo)
    manifest = load_round(repo)
    tag, pin = manifest.pins["alpha/general"]
    for bad in (
        replace(tag, commit="a" * 40),
        replace(tag, commit="missing"),
        replace(pin, commit="b" * 40),
    ):
        with pytest.raises(QpdaError, match="conflicting commit"):
            merge_rounds(manifest, Round(manifest.reviewers, {"alpha/new": (bad,)}))
    with pytest.raises(QpdaError, match="Conflicting component pins"):
        record_pins(repo, {"alpha/general": (pin,)})
    assert load_round(repo) == manifest


@pytest.mark.skipif(shutil.which("rsync") is None, reason="rsync is needed to exchange rounds")
def test_sync_compares_manifests_before_copying_evidence(repo: Path, tmp_path: Path) -> None:
    prepare_round(repo)
    remote = tmp_path / "remote"
    (remote / "reviews").mkdir(parents=True)
    assert main(["--root", str(repo), "sync-round", str(remote)]) == 0
    assert (remote / CODEX_RUN / "report.md").is_file()
    assert load_round(remote) == load_round(repo)
    (repo / ROUND).unlink()
    (remote / "reviews/new").touch()
    sync_round(repo, str(remote))
    assert (repo / "reviews/new").is_file()
    pins = load_round(repo).pins
    record_pins(repo, {"beta/new": pins["beta/ui"]})
    sync_round(repo, str(remote))
    assert load_round(repo) == load_round(remote)
    (remote / "reviews/other").touch()
    replace_in(remote / ROUND, "v1.2.0", "v1.2.1")
    originals = [(folder / ROUND).read_bytes() for folder in (repo, remote)]
    with pytest.raises(QpdaError, match="Conflicting component pins"):
        sync_round(repo, str(remote))
    assert [(folder / ROUND).read_bytes() for folder in (repo, remote)] == originals
    assert not (repo / "reviews/other").exists()


def test_sync_detects_failure(repo: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    make_executable(repo, "rsync", "exit 7")
    monkeypatch.setenv("PATH", str(repo))
    with pytest.raises(QpdaError, match="status 7"):
        sync_round(repo, "remote")
