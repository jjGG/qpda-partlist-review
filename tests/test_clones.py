"""Tests for cloning the tools' components once and copying them into runs."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from typing import TYPE_CHECKING

import pytest

from qpda_partlist_review.clones import clone_tool, copy_sources, load_clones
from qpda_partlist_review.errors import QpdaError
from qpda_partlist_review.runner import RunRequest, run
from qpda_partlist_review.tools import Component, load_tool
from support import replace_in

if TYPE_CHECKING:
    from pathlib import Path


def _components(repo: Path) -> tuple[Component, ...]:
    return load_tool(repo, "alpha").components


def _source(folder: Path, tag: str | None = None) -> tuple[str, str]:
    """Create a repository with one commit, and an annotated tag if given.

    Returns:
        Its ``file://`` URL and the commit.
    """
    folder.mkdir()
    # The commit needs an author and the annotated tag a tagger; CI has no git identity.
    git = ["git", "-C", str(folder), "-c", "user.name=Reviewer", "-c", "user.email=r@example.org"]
    subprocess.run([*git, "init", "-q"], check=True)
    (folder / "code.R").write_text("f <- function(x) x\n", encoding="utf-8")
    subprocess.run([*git, "add", "code.R"], check=True)
    subprocess.run([*git, "commit", "--no-gpg-sign", "-qm", "Fixture commit"], check=True)
    if tag is not None:
        subprocess.run([*git, "tag", "--no-sign", "-a", tag, "-m", "Fixture tag"], check=True)
    commit = subprocess.check_output([*git, "rev-parse", "HEAD"], text=True).strip()
    return f"file://{folder}", commit


@pytest.fixture
def pinned(repo: Path, tmp_path: Path) -> tuple[str, str]:
    """Point the alpha entry at two local repositories: alphalib by tag, alphaapp by commit.

    Returns:
        The commits of alphalib and alphaapp.
    """
    library, library_commit = _source(tmp_path / "alphalib", tag="v1.2.0")
    app, app_commit = _source(tmp_path / "alphaapp")
    entry = repo / "tools/alpha.yaml"
    replace_in(entry, "https://example.org/alpha/alphalib", library)
    replace_in(entry, "https://example.org/alpha/alphaapp", app)
    replace_in(entry, "0123456789abcdef0123456789abcdef01234567", app_commit)
    return library_commit, app_commit


def test_clone_resolves_tags_and_commits_once(repo: Path, pinned: tuple[str, str]) -> None:
    clones = clone_tool(repo, "alpha", _components(repo))
    assert [(clone.name, clone.commit) for clone in clones] == [
        ("alphalib", pinned[0]),
        ("alphaapp", pinned[1]),
    ]
    record = json.loads((repo / "clones/alpha/clones.json").read_text(encoding="utf-8"))
    assert [item["commit"] for item in record["components"]] == list(pinned)
    assert (repo / "clones/alpha/alphalib/code.R").is_file()
    marker = repo / "clones/alpha/alphalib/kept"
    marker.write_text("", encoding="utf-8")
    assert clone_tool(repo, "alpha", _components(repo)) == clones
    assert marker.is_file()


def test_synced_round_uses_commit_even_when_tag_disappears(
    repo: Path, pinned: tuple[str, str], tmp_path: Path
) -> None:
    subprocess.run(["git", "-C", str(tmp_path / "alphalib"), "tag", "-d", "v1.2.0"], check=True)
    component = _components(repo)[0]
    resolved = {(component.repository, component.version): pinned[0]}
    clone = clone_tool(repo, "alpha", (component,), commits=resolved)[0]
    assert (clone.version, clone.commit) == ("v1.2.0", pinned[0])


def test_changed_pin_clones_again(repo: Path, pinned: tuple[str, str], tmp_path: Path) -> None:
    clone_tool(repo, "alpha", _components(repo))
    marker = repo / "clones/alpha/alphalib/kept"
    marker.write_text("", encoding="utf-8")
    other, commit = _source(tmp_path / "other")
    replace_in(repo / "tools/alpha.yaml", f"file://{tmp_path / 'alphalib'}", other)
    replace_in(repo / "tools/alpha.yaml", "version: v1.2.0", f'version: "{commit}"')
    assert clone_tool(repo, "alpha", _components(repo))[0].commit == commit
    assert not marker.exists()


def test_failed_clone_is_reported(repo: Path, tmp_path: Path) -> None:
    replace_in(
        repo / "tools/alpha.yaml", "https://example.org/alpha/alphalib", f"file://{tmp_path}/no"
    )
    with pytest.raises(QpdaError, match="git fetch"):
        clone_tool(repo, "alpha", _components(repo))


def test_run_copies_are_read_only_and_have_no_git(
    repo: Path, pinned: tuple[str, str], tmp_path: Path
) -> None:
    clone_tool(repo, "alpha", _components(repo))
    clones = load_clones(repo, "alpha", load_tool(repo, "alpha").components)
    run_dir = tmp_path / "run"
    copy_sources(repo, "alpha", clones, run_dir)
    code = run_dir / "src/alphalib/code.R"
    assert code.read_text(encoding="utf-8") == "f <- function(x) x\n"
    assert not (run_dir / "src/alphalib/.git").exists()
    assert not os.access(code, os.W_OK)
    assert not os.access(code.parent, os.W_OK)


def test_run_copies_keep_links_without_locking_their_targets(repo: Path, tmp_path: Path) -> None:
    outside = tmp_path / "shared.txt"
    outside.write_text("shared\n", encoding="utf-8")
    (repo / "clones/alpha/alphalib/shared.txt").symlink_to(outside)
    clones = load_clones(repo, "alpha", load_tool(repo, "alpha").components)
    run_dir = tmp_path / "run"
    copy_sources(repo, "alpha", clones, run_dir)
    link = run_dir / "src/alphalib/shared.txt"
    assert link.is_symlink()
    assert link.readlink() == outside
    assert os.access(outside, os.W_OK)
    assert not os.access(run_dir / "src/alphalib/R/normalise.R", os.W_OK)


def test_missing_git_is_reported(
    repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    shutil.rmtree(repo / "clones/alpha")
    monkeypatch.setenv("PATH", str(tmp_path / "no-bin"))
    with pytest.raises(QpdaError, match="git: not found on PATH"):
        clone_tool(repo, "alpha", _components(repo))


def test_a_partial_clone_keeps_the_record_of_the_others(
    repo: Path, pinned: tuple[str, str]
) -> None:
    clone_tool(repo, "alpha", _components(repo))
    library = _components(repo)[0]
    assert clone_tool(repo, "alpha", (library,))[0].commit == pinned[0]
    record = json.loads((repo / "clones/alpha/clones.json").read_text(encoding="utf-8"))
    assert [item["name"] for item in record["components"]] == ["alphalib", "alphaapp"]


def test_a_run_clones_what_is_missing(repo: Path, pinned: tuple[str, str], tmp_path: Path) -> None:
    shutil.rmtree(repo / "clones/alpha")
    result = run(
        repo,
        RunRequest(
            "alpha", "normalisation", "codex", "gpt-6.2-sol", workdir_base=tmp_path, execute=False
        ),
    )
    assert (result.run_dir / "src/alphaapp/code.R").is_file()
    record = json.loads((repo / "clones/alpha/clones.json").read_text(encoding="utf-8"))
    assert [item["commit"] for item in record["components"]] == list(pinned)
