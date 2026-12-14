"""Tests for checking the chapter documents and rendering the skill references."""

from __future__ import annotations

import shutil
from typing import TYPE_CHECKING

import pytest

from qpda_partlist_review.errors import QpdaError
from qpda_partlist_review.sync import SKILLS, sync
from support import REPO_ROOT, replace_in

if TYPE_CHECKING:
    from pathlib import Path


def test_sync_writes_the_runs_reference_and_the_chapters(repo: Path) -> None:
    written = sync(repo)
    for skill in SKILLS:
        references = repo / "skills" / skill / "references"
        assert (references / "runs.md").is_file()
        for chapter in ("general", "qp"):
            copy = references / "config" / "standards" / f"{chapter}.md"
            assert copy.read_bytes() == (repo / f"config/standards/{chapter}.md").read_bytes()
    assert len(written) == 2 * 3  # per skill: runs.md and two chapter documents
    assert sync(repo, check=True) == []


def test_both_skills_get_the_same_runs_reference(repo: Path) -> None:
    sync(repo)
    reviewer, adversary = [repo / "skills" / skill / "references" / "runs.md" for skill in SKILLS]
    runs = reviewer.read_text(encoding="utf-8")
    assert adversary.read_text(encoding="utf-8") == runs
    assert (
        "## Normalisation\n\n- id: `normalisation`\n"
        "- chapter: QPDA standards (synthetic) (`qp`)\n- sections: QP1 Normalisation\n"
    ) in runs
    assert (
        "- `QP1.2` Retention of unnormalised values: "
        "[config/standards/qp.md#L13](config/standards/qp.md#L13)\n"
    ) in runs
    assert (
        "### Feature rows\n\n#### QP1 Normalisation\n\n"
        "- choice among several normalisation methods\n- median centring\n"
    ) in runs
    assert runs.endswith("### Feature rows\n\nNo feature rows.\n")


@pytest.mark.parametrize(
    ("file", "old", "new", "message"),
    [
        ("config/standards/qp.md", "[**QP1.1**]{#QP1_1}", "QP1.1", r"QP1\.1: tables \('QP1'"),
        (
            "config/standards.tsv",
            "qp.md#L13",
            "qp.md#L14",
            r"QP1\.2: tables \('QP1', 'config/standards/qp\.md#L14'\), "
            r"document \('QP1', 'config/standards/qp\.md#L13'\)",
        ),
        ("config/standards/qp.md", "### UI", "### Interface", r"sections of qp: found"),
        ("config/chapters.tsv", "qp.md#L1", "qp.md#L2", r"chapter qp: 'QPDA standards"),
        (
            "config/standards/qp.md",
            "- [**QP2.0**]{#QP2_0}",
            "### Extra\n\n- [**QP2.0**]{#QP2_0}",
            r"sections of qp are not numbered QP1, QP2, QP3",
        ),
    ],
)
def test_sync_requires_the_documents_to_match_the_tables(
    repo: Path, file: str, old: str, new: str, message: str
) -> None:
    replace_in(repo / file, old, new)
    with pytest.raises(QpdaError, match=message):
        sync(repo)


def test_headings_inside_code_fences_are_text(repo: Path) -> None:
    replace_in(
        repo / "config/standards/general.md",
        "Synthetic chapter intro.",
        "Synthetic chapter intro.\n\n```r\n### not a section\n```",
    )
    with pytest.raises(QpdaError, match=r"sections of general: found \[\('Documentation'"):
        sync(repo)


def test_sections_without_feature_rows_get_no_heading(repo: Path) -> None:
    (repo / "config/runs.tsv").write_text(
        "id\tchapter\ttitle\ngeneral\tgeneral\tGeneral\nnormalisation\tqp\tNormalisation\n",
        encoding="utf-8",
    )
    (repo / "config/run_sections.tsv").write_text(
        "run\tsection\ngeneral\tG1\nnormalisation\tQP1\nnormalisation\tQP2\n", encoding="utf-8"
    )
    sync(repo)
    runs = (repo / "skills/qpda-review/references/runs.md").read_text(encoding="utf-8")
    normalisation = runs[runs.index("## Normalisation") :]
    assert "- sections: QP1 Normalisation, QP2 UI\n" in normalisation
    assert normalisation.endswith(
        "### Feature rows\n\n#### QP1 Normalisation\n\n"
        "- choice among several normalisation methods\n- median centring\n"
    )


def test_check_reports_drift_without_writing(repo: Path) -> None:
    sync(repo)
    replace_in(repo / "config/features.tsv", "median centring", "mean centring")
    drift = sync(repo, check=True)
    assert set(drift) == {repo / "skills" / skill / "references" / "runs.md" for skill in SKILLS}
    assert all("median centring" in path.read_text(encoding="utf-8") for path in drift)
    sync(repo)
    assert sync(repo, check=True) == []


@pytest.mark.parametrize(
    "stale", ["standards/general.md", "config/qpda-standards.md", "partlist.md"]
)
def test_stale_references_are_removed(repo: Path, stale: str) -> None:
    sync(repo)
    path = repo / "skills" / "qpda-review" / "references" / stale
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("old", encoding="utf-8")
    assert sync(repo, check=True) == [path]
    assert sync(repo) == [path]
    assert not path.exists()


def test_real_chapters_render_without_drift_in_a_copy(tmp_path: Path) -> None:
    copy = tmp_path / "repo"
    copy.mkdir()
    shutil.copytree(REPO_ROOT / "config", copy / "config")
    sync(copy)
    assert sync(copy, check=True) == []


def test_repository_has_no_drift() -> None:
    """Fails when the tables or chapter documents changed without running ``qpdac sync``."""
    assert sync(REPO_ROOT, check=True) == []
