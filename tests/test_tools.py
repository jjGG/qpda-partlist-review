"""Tests for reading and validating tool entries."""

from __future__ import annotations

import shutil
from typing import TYPE_CHECKING

import pytest

from qpda_partlist_review.errors import QpdaError
from qpda_partlist_review.partlist import load_partlist
from qpda_partlist_review.tools import load_tool, tool_ids
from support import REPO_ROOT, replace_in

if TYPE_CHECKING:
    from pathlib import Path

ENTRIES = sorted([*REPO_ROOT.glob("tools/*.yaml"), *REPO_ROOT.glob("tools/archived/*.yaml")])
"""The repository's tool entries, active and archived."""


@pytest.mark.parametrize("entry", ENTRIES, ids=lambda path: path.relative_to(REPO_ROOT).as_posix())
def test_repository_tool_entries_load(tmp_path: Path, entry: Path) -> None:
    """An archived entry must load too, so that moving it back to ``tools/`` just works."""
    shutil.copytree(REPO_ROOT / "config", tmp_path / "config")
    (tmp_path / "tools").mkdir()
    shutil.copy(entry, tmp_path / "tools" / entry.name)
    assert load_tool(tmp_path, entry.stem).tool == entry.stem


def test_every_active_tool_includes_software_packaging() -> None:
    partlist = load_partlist(REPO_ROOT)
    run = partlist.run("sp")
    for tool in tool_ids(REPO_ROOT):
        entry = load_tool(REPO_ROOT, tool)
        assert run in entry.runs(partlist), tool
        assert set(run.section_ids()).isdisjoint(entry.excluded_sections), tool


def test_tool_entry_guide_example_covers_every_run(tmp_path: Path) -> None:
    """The example must work as copied, with AlphaBase only in the run that includes QP1."""
    guide = (REPO_ROOT / "docs" / "tool-entry.md").read_text(encoding="utf-8")
    example = guide.split("```yaml\n", 1)[1].split("```", 1)[0]
    shutil.copytree(REPO_ROOT / "config", tmp_path / "config")
    (tmp_path / "tools").mkdir()
    (tmp_path / "tools" / "alphapepttools.yaml").write_text(example, encoding="utf-8")
    entry = load_tool(tmp_path, "alphapepttools")
    partlist = load_partlist(tmp_path)
    runs = entry.runs(partlist)
    assert runs == partlist.runs
    for run in runs:
        expected = ["alphapepttools"]
        if run.id == "data_preparation":
            expected.append("alphabase")
        assert [component.name for component in entry.components_for(run)] == expected


def test_load_tool_reads_components_and_papers(repo: Path) -> None:
    entry = load_tool(repo, "alpha")
    assert entry.title == "Alpha suite"
    assert [component.name for component in entry.components] == ["alphalib", "alphaapp"]
    assert entry.components[1].version == "0123456789abcdef0123456789abcdef01234567"
    assert entry.papers == ("10.1234/alpha.2024.1",)
    assert (entry.chapters, entry.excluded_sections) == (("general", "qp"), ())
    assert [run.id for run in entry.runs(load_partlist(repo))] == ["general", "normalisation", "ui"]


def test_a_tool_runs_only_its_chapters(repo: Path) -> None:
    replace_in(repo / "tools/alpha.yaml", "chapters: [general, qp]", "chapters: [general]")
    assert [run.id for run in load_tool(repo, "alpha").runs(load_partlist(repo))] == ["general"]


def test_a_component_with_sections_is_read_only_in_their_runs(repo: Path) -> None:
    replace_in(
        repo / "tools/alpha.yaml", "    language: R\n", "    language: R\n    sections: [QP1]\n"
    )
    entry, partlist = load_tool(repo, "alpha"), load_partlist(repo)
    names = {run.id: [c.name for c in entry.components_for(run)] for run in partlist.runs}
    assert names == {
        "general": ["alphaapp"],
        "normalisation": ["alphalib", "alphaapp"],
        "ui": ["alphaapp"],
    }


def test_tool_without_papers(repo: Path) -> None:
    assert load_tool(repo, "beta").papers == ()


def test_tool_ids_lists_entries(repo: Path) -> None:
    assert tool_ids(repo) == ["alpha", "beta"]


@pytest.mark.parametrize(
    ("old", "new", "message"),
    [
        ("tool: alpha", "tool: gamma", "tool is 'gamma', but the file name says 'alpha'"),
        ("schema: 2", "schema: 1", "unsupported schema 1"),
        ("version: v1.2.0", "version: 1.10", "expected a string, got 1.1; quote it in YAML"),
        ("  - name: alphaapp", "  - name: alphalib", "duplicate component 'alphalib'"),
        ("papers:", "    sections: [QP9]\npapers:", 'sections: "QP9" is not one of'),
        ("papers:", "    sections: []\npapers:", "expected at least one section id"),
        ("papers:", "    sections: [QP2, QP2]\npapers:", "duplicate section 'QP2'"),
        ("papers:", "excluded_sections: [QP9]\npapers:", 'excluded_sections: "QP9"'),
        ("papers:", "excluded_sections: [QP2, QP2]\npapers:", "duplicate section 'QP2'"),
        ("chapters: [general, qp]", "chapters: [qp]", "chapters: must include 'general'"),
        (
            "chapters: [general, qp]",
            "chapters: [general, bayes]",
            'chapters: "bayes" is not one of',
        ),
        ("chapters: [general, qp]", "chapters: [general, qp, qp]", "duplicate chapter 'qp'"),
        (
            "chapters: [general, qp]",
            "chapters: [general]\nexcluded_sections: [QP2]",
            'excluded_sections: "QP2" is not one of',
        ),
    ],
)
def test_invalid_tool_entry_is_rejected(repo: Path, old: str, new: str, message: str) -> None:
    replace_in(repo / "tools" / "alpha.yaml", old, new)
    with pytest.raises(QpdaError, match=message):
        load_tool(repo, "alpha")


def test_tool_needs_a_component(repo: Path) -> None:
    path = repo / "tools/alpha.yaml"
    entry = path.read_text(encoding="utf-8")
    start, end = entry.index("components:"), entry.index("papers:")
    path.write_text(f"{entry[:start]}components: []\n{entry[end:]}", encoding="utf-8")
    with pytest.raises(
        QpdaError, match=r"alpha\.yaml\.components: expected at least one repository"
    ):
        load_tool(repo, "alpha")


@pytest.mark.parametrize("exclusion", ["", "excluded_sections: [QP1]\n"])
def test_tool_must_cover_every_run(repo: Path, exclusion: str) -> None:
    path = repo / "tools/alpha.yaml"
    entry = path.read_text(encoding="utf-8").replace(
        "    language: R", "    language: R\n    sections: [QP2]"
    )
    path.write_text(entry.replace("papers:", f"{exclusion}papers:"), encoding="utf-8")
    with pytest.raises(QpdaError, match="no component configured for general, normalisation"):
        load_tool(repo, "alpha")


def test_missing_tool_entry(repo: Path) -> None:
    with pytest.raises(QpdaError, match=r"gamma\.yaml: file not found"):
        load_tool(repo, "gamma")
