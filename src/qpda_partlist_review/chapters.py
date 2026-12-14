"""Reading a chapter document: its heading and intro, its sections and their standards.

A chapter document is laid out as rOpenSci's standards chapters are: one ``##`` heading with
the chapter's intro, then one ``###`` heading per section, each with the section's intro, any
``####`` subsections and its standards. Lines inside code fences are text, never headings.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import TYPE_CHECKING

from qpda_partlist_review.errors import QpdaError

if TYPE_CHECKING:
    from pathlib import Path

STANDARD_ENTRY = re.compile(r"^\s*- \[\*\*([A-Z][A-Z0-9.-]*[a-z]*)\*\*\]\{#[^}]+\}")
"""Start of a standard or sub-standard, e.g. ``- [**G2.3a**]{#G2_3a}``."""

HEADING = re.compile(r"^(#{2,3}) (.*?)[ \t]*(?:\{#[^}]*\})?[ \t]*$")
"""A chapter (``##``) or section (``###``) heading, with an optional bookdown id."""

READER_ONLY_LINE = re.compile(r"^\s*(?:- )?References:")
"""A line for human readers only, such as a standard's references; prompts leave it out."""

ORIGINAL_LINK = re.compile(r" \(\[original\]\([^)]*\)\)")
"""The link from a reworded standard to its original wording; prompts leave it out."""

ANCHORED_CODE = re.compile(r"\[\*\*([^*\]]+)\*\*\]\{#[^}]+\}")
"""A standard's code with its bookdown anchor, e.g. ``[**G2.3a**]{#G2_3a}``; prompts keep the
bold code."""

LINK = re.compile(r"\[([^\]]+)\]\([^)]*\)")
"""A Markdown link; prompts keep its text."""

HTML_TAG = re.compile(r"</?(?:a|b|br|details|p|summary)\b[^>]*>")
"""The HTML tags of rOpenSci's collapsible notes; prompts keep their text."""

SUBHEADING = re.compile(r"^#(#{2,} )", re.MULTILINE)
"""A heading below a section's; prompts move it up one level, as their sections are ``##``."""


@dataclass(frozen=True)
class SectionText:
    """One section of a chapter document; lines ``line`` to ``end - 1``, counted from 1."""

    title: str
    line: int
    end: int


@dataclass(frozen=True)
class EntryText:
    """One standard's entry: its code, its line and the index of its section."""

    code: str
    line: int
    section: int


@dataclass(frozen=True)
class ChapterText:
    """A chapter document, split into its intro and its sections."""

    path: str
    lines: tuple[str, ...]
    title: str
    line: int
    sections: tuple[SectionText, ...]
    entries: tuple[EntryText, ...]

    def intro(self) -> str:
        """Return the chapter's intro, without its heading, as a prompt gives it."""
        end = self.sections[0].line if self.sections else len(self.lines) + 1
        return _prompt_text(self.lines[self.line : end - 1])

    def section(self, index: int) -> str:
        """Return section ``index`` without its heading, as a prompt gives it."""
        section = self.sections[index]
        return _prompt_text(self.lines[section.line : section.end - 1])


def read_chapter(root: Path, path: str) -> ChapterText:
    """Read the chapter document ``path``, relative to ``root``.

    Raises:
        QpdaError: If the file is missing, has no or several ``##`` headings, or has a
            standard outside any section.
    """
    file = root / path
    if not file.is_file():
        msg = f"{file}: file not found"
        raise QpdaError(msg)
    lines = tuple(file.read_text(encoding="utf-8").splitlines())
    chapter: tuple[str, int] | None = None
    starts: list[tuple[str, int]] = []
    entries: list[EntryText] = []
    for number, line in _outside_fences(lines):
        if heading := HEADING.match(line):
            if heading[1] == "###":
                starts.append((heading[2], number))
            elif chapter is not None:
                msg = f"{path}:{number}: a second chapter heading"
                raise QpdaError(msg)
            else:
                chapter = (heading[2], number)
        elif entry := STANDARD_ENTRY.match(line):
            if not starts:
                msg = f"{path}:{number}: standard {entry[1]} outside any section"
                raise QpdaError(msg)
            entries.append(EntryText(entry[1], number, len(starts) - 1))
    if chapter is None:
        msg = f"{path}: no chapter heading (##)"
        raise QpdaError(msg)
    ends = [line for _, line in starts[1:]] + [len(lines) + 1]
    sections = tuple(
        SectionText(title, line, end) for (title, line), end in zip(starts, ends, strict=True)
    )
    return ChapterText(path, lines, chapter[0], chapter[1], sections, tuple(entries))


def _outside_fences(lines: tuple[str, ...]) -> list[tuple[int, str]]:
    """Return the numbered lines that are not in a code fence or a fence marker."""
    kept: list[tuple[int, str]] = []
    fence = False
    for number, line in enumerate(lines, start=1):
        if line.startswith("```"):
            fence = not fence
        elif not fence:
            kept.append((number, line))
    return kept


def _prompt_text(lines: tuple[str, ...]) -> str:
    """Return ``lines`` as a prompt gives them: plain Markdown needing nothing outside it.

    Reader-only lines, links to the original wording, anchors, link targets and HTML tags go;
    subheadings move up one level. Code fences stay as they are.
    """
    kept = [ORIGINAL_LINK.sub("", line) for line in lines if not READER_ONLY_LINE.match(line)]
    out: list[str] = []
    prose: list[str] = []
    fence = False
    for line in kept:
        if fence or line.startswith("```"):
            if not fence:
                out += _plain(prose)
                prose = []
            out.append(line)
            fence = fence != line.startswith("```")
        else:
            prose.append(line)
    out += _plain(prose)
    return "\n".join(out).strip("\n")


def _plain(lines: list[str]) -> list[str]:
    """Return prose lines without anchors, link targets and HTML tags.

    Subheadings move one level up and runs of blank lines are cut to one. Links are replaced in
    the joined text, as their text may wrap.
    """
    if not lines:
        return []
    text = ANCHORED_CODE.sub(r"**\1**", "\n".join(lines))
    text = SUBHEADING.sub(r"\1", HTML_TAG.sub("", LINK.sub(r"\1", text)))
    kept: list[str] = []
    for line in text.split("\n"):
        if line.strip():
            kept.append(line)
        elif not kept or kept[-1]:
            kept.append("")
    return kept
