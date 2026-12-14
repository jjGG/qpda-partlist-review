"""Check the chapter documents against the tables and render each skill's references."""

from __future__ import annotations

from typing import TYPE_CHECKING

from qpda_partlist_review.chapters import ChapterText, read_chapter
from qpda_partlist_review.errors import QpdaError
from qpda_partlist_review.partlist import Chapter, Partlist, Run, load_partlist

if TYPE_CHECKING:
    from pathlib import Path

SKILLS = ("qpda-review", "qpda-adversary-review")
"""Skill folders under ``skills/`` that receive the references."""

RUNS_REFERENCE = "runs.md"
"""Each skill's reference listing every run: its sections, standards and feature rows."""

MANAGED = ("partlist.md", "standards", "config")
"""Paths under each skill's ``references/`` that ``sync`` owns; files there without a source
are removed."""

COMMENT = (
    "<!-- Rendered from config/chapters.tsv, config/sections.tsv, config/standards.tsv, "
    "config/runs.tsv, config/run_sections.tsv, config/features.tsv and "
    "config/feature_terms.tsv by `qpdac sync`. -->"
)
"""Maintainer note for generated Markdown."""


def check_chapters(root: Path, partlist: Partlist) -> None:
    """Check that each chapter document holds its sections and standards where the tables do.

    Raises:
        QpdaError: If a heading, a section or a standard is not where ``chapters.tsv``,
            ``sections.tsv`` or ``standards.tsv`` says, or a document has a standard the tables
            lack.
    """
    wrong: list[str] = []
    for chapter in partlist.chapters:
        wrong += _chapter_mismatches(chapter, read_chapter(root, chapter.path()))
    if wrong:
        raise QpdaError("chapter documents do not match the tables: " + "; ".join(wrong))


def _chapter_mismatches(chapter: Chapter, text: ChapterText) -> list[str]:
    wrong: list[str] = []
    found = f"{text.path}#L{text.line}"
    if (text.title, found) != (chapter.title, chapter.location):
        wrong.append(f"chapter {chapter.id}: {text.title!r} at {found}")
    headings = [(section.title, f"{text.path}#L{section.line}") for section in text.sections]
    expected = [(section.title, section.location) for section in chapter.sections]
    if headings != expected:
        wrong.append(f"sections of {chapter.id}: found {headings}")
    numbered = [f"{chapter.prefix}{index + 1}" for index in range(len(text.sections))]
    if [section.id for section in chapter.sections] != numbered:
        wrong.append(f"sections of {chapter.id} are not numbered {', '.join(numbered)}")
    entries = {
        entry.code: (f"{chapter.prefix}{entry.section + 1}", f"{text.path}#L{entry.line}")
        for entry in text.entries
    }
    standards = {
        standard.code: (standard.section, standard.location)
        for section in chapter.sections
        for standard in section.standards
    }
    for code in sorted(entries.keys() | standards.keys()):
        if entries.get(code) != standards.get(code):
            wrong.append(f"{code}: tables {standards.get(code)}, document {entries.get(code)}")
    return wrong


def expected_files(root: Path) -> dict[Path, bytes]:
    """Return every file ``sync`` maintains under ``root``, with its expected content."""
    partlist = load_partlist(root)
    check_chapters(root, partlist)
    reference = _runs_reference(partlist).encode("utf-8")
    files: dict[Path, bytes] = {}
    for skill in SKILLS:
        references = root / "skills" / skill / "references"
        files[references / RUNS_REFERENCE] = reference
        for chapter in partlist.chapters:
            files[references / chapter.path()] = (root / chapter.path()).read_bytes()
    return files


def sync(root: Path, check: bool = False) -> list[Path]:
    """Bring each skill's references in line with the tables and the chapter documents.

    Args:
        root: Repository root.
        check: If true, change nothing and only report the files that differ.

    Returns:
        The files that differ from their source (written, or to be written, or removed: a
        file under ``MANAGED`` without a source), sorted.
    """
    expected = expected_files(root)
    stale = [
        path
        for skill in SKILLS
        for name in MANAGED
        for path in _files(root / "skills" / skill / "references" / name)
        if path not in expected
    ]
    drift = [
        path
        for path, content in expected.items()
        if not path.is_file() or path.read_bytes() != content
    ]
    if not check:
        for path in drift:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(expected[path])
        for path in stale:
            path.unlink()
    return sorted(drift + stale)


def _files(path: Path) -> list[Path]:
    if path.is_file():
        return [path]
    return sorted(item for item in path.rglob("*") if item.is_file())


def _runs_reference(partlist: Partlist) -> str:
    lines = ["# Runs", "", COMMENT, ""]
    for run in partlist.runs:
        lines += [run_reference(run), ""]
    return "\n".join(lines)


def run_reference(run: Run) -> str:
    """Return one run's block of the skills' runs reference.

    The block names the chapter, sections, standards and feature rows.
    """
    sections = ", ".join(f"{section.id} {section.title}" for section in run.sections)
    lines = [
        f"## {run.title}",
        "",
        f"- id: `{run.id}`",
        f"- chapter: {run.chapter.title} (`{run.chapter.id}`)",
        f"- sections: {sections}",
        "",
        "### Standards",
        "",
        *(
            f"- `{standard.code}` {standard.label}: [{standard.location}]({standard.location})"
            for standard in run.standards()
        ),
        "",
        "### Feature rows",
        "",
        feature_rows(run, "####"),
    ]
    return "\n".join(lines)


def feature_rows(run: Run, heading: str) -> str:
    """Return the run's feature rows with their scope and PSI terms.

    The rows sit under a ``heading`` heading per section that has any; the text is
    "No feature rows." if its sections have none.
    """
    if not run.features():
        return "No feature rows."
    lines: list[str] = []
    for section in run.sections:
        if not section.features:
            continue
        lines += [f"{heading} {section.id} {section.title}", ""]
        for feature in section.features:
            lines.append(f"- {feature.label}")
            if feature.description:
                lines.append(f"    - Scope. {feature.description}")
            if feature.psi_terms:
                terms = ", ".join(
                    f"{ref.term.label} ({ref.relation}, {ref.snapshot}/{ref.term.id})"
                    for ref in feature.psi_terms
                )
                lines.append(f"    - PSI draft terms. {terms}")
        lines.append("")
    return "\n".join(lines).rstrip("\n")
