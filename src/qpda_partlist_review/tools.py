"""Tool entries read from ``tools/<tool>.yaml`` (schema in ``docs/tool-entry.md``)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from qpda_partlist_review.errors import QpdaError
from qpda_partlist_review.fields import (
    integer,
    mapping,
    mappings,
    one_of,
    read_yaml,
    text,
    texts,
    unique,
)
from qpda_partlist_review.partlist import Partlist, Run, load_partlist

if TYPE_CHECKING:
    from pathlib import Path

TOOLS_DIR = "tools"
"""Folder of the tool entries, relative to the repository root."""

ARCHIVED_TOOLS_DIR = f"{TOOLS_DIR}/archived"
"""Tool entries kept for provenance after removal from the review grid."""

TOOL_SCHEMA = 2
"""Tool entry schema: chapters, excluded sections and component sections."""

REQUIRED_CHAPTER = "general"
"""The chapter every tool is reviewed in."""


@dataclass(frozen=True)
class Component:
    """One repository that is part of a tool, pinned at a version."""

    name: str
    repository: str
    version: str
    licence: str
    language: str
    sections: tuple[str, ...] | None = None
    """The sections the component is read for; None: every run."""


@dataclass(frozen=True)
class ToolEntry:
    """The configured repositories, chapters, excluded sections and papers for a tool."""

    tool: str
    title: str
    components: tuple[Component, ...]
    papers: tuple[str, ...]
    chapters: tuple[str, ...]
    """The chapters the tool is reviewed in; ``general`` is always one."""
    excluded_sections: tuple[str, ...] = ()
    """Sections the tool leaves out: still reviewed, but left out of its scores."""

    def runs(self, partlist: Partlist) -> tuple[Run, ...]:
        """Return the runs of the tool's chapters, in table order."""
        return tuple(run for run in partlist.runs if run.chapter.id in self.chapters)

    def components_for(self, run: Run) -> tuple[Component, ...]:
        """Return the repositories read in a review of ``run``."""
        sections = set(run.section_ids())
        return tuple(
            c for c in self.components if c.sections is None or sections.intersection(c.sections)
        )


def tool_path(root: Path, tool_id: str) -> Path:
    """Return the path of the tool entry ``tool_id``."""
    return root / TOOLS_DIR / f"{tool_id}.yaml"


def tool_ids(root: Path) -> list[str]:
    """Return the ids of all tool entries under ``root``, sorted."""
    return sorted(path.stem for path in (root / TOOLS_DIR).glob("*.yaml"))


def load_tool(root: Path, tool_id: str, *, book: Partlist | None = None) -> ToolEntry:
    """Read and validate a tool entry.

    Args:
        root: Repository root.
        book: Already validated chapters and runs when reading the full registry.
        tool_id: Tool id, the file name of ``tools/<tool_id>.yaml`` without extension.

    Returns:
        The validated tool entry.

    Raises:
        QpdaError: If the entry is missing or malformed, its tool id disagrees with the file
            name, component names repeat, ``chapters`` lacks ``general`` or names an unknown
            chapter, a section list names an unknown section, or a run has no component.
    """
    path = tool_path(root, tool_id)
    where = f"{TOOLS_DIR}/{path.name}"
    data = mapping(read_yaml(path), where)
    if integer(data, "schema", where) != TOOL_SCHEMA:
        msg = f"{where}: unsupported schema {data['schema']!r}; expected {TOOL_SCHEMA}"
        raise QpdaError(msg)
    entry = ToolEntry(
        tool=text(data, "tool", where),
        title=text(data, "title", where),
        components=tuple(
            _component(item, label) for item, label in mappings(data, "components", where)
        ),
        papers=tuple(
            text(item, "doi", label)
            for item, label in mappings(data, "papers", where, optional=True)
        ),
        chapters=texts(data, "chapters", where),
        excluded_sections=texts(data, "excluded_sections", where, optional=True),
    )
    if entry.tool != tool_id:
        msg = f"{where}: tool is {entry.tool!r}, but the file name says {tool_id!r}"
        raise QpdaError(msg)
    if not entry.components:
        msg = f"{where}.components: expected at least one repository"
        raise QpdaError(msg)
    unique([component.name for component in entry.components], "component", where)
    partlist = book or load_partlist(root)
    unique(list(entry.chapters), "chapter", f"{where}.chapters")
    for chapter in entry.chapters:
        one_of(chapter, tuple(c.id for c in partlist.chapters), f"{where}.chapters")
    if REQUIRED_CHAPTER not in entry.chapters:
        msg = f"{where}.chapters: must include {REQUIRED_CHAPTER!r}"
        raise QpdaError(msg)
    own_sections = tuple(
        section.id
        for chapter in partlist.chapters
        if chapter.id in entry.chapters
        for section in chapter.sections
    )
    unique(list(entry.excluded_sections), "section", f"{where}.excluded_sections")
    for section in entry.excluded_sections:
        one_of(section, own_sections, f"{where}.excluded_sections")
    for component in entry.components:
        for section in component.sections or ():
            one_of(section, own_sections, f"{where}: component {component.name!r} sections")
    uncovered = [run.id for run in entry.runs(partlist) if not entry.components_for(run)]
    if uncovered:
        msg = f"{where}: no component configured for {', '.join(uncovered)}"
        raise QpdaError(msg)
    return entry


def _component(data: dict[str, object], where: str) -> Component:
    sections = None
    if "sections" in data:
        sections = texts(data, "sections", where)
        if not sections:
            msg = f"{where}.sections: expected at least one section id"
            raise QpdaError(msg)
        unique(list(sections), "section", f"{where}.sections")
    return Component(
        name=text(data, "name", where),
        repository=text(data, "repository", where),
        version=text(data, "version", where),
        licence=text(data, "licence", where),
        language=text(data, "language", where),
        sections=sections,
    )
