"""Resolve comparison sets to active tools and their ordered runs."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from qpda_partlist_review.errors import QpdaError
from qpda_partlist_review.partlist import Partlist, Run, load_partlist
from qpda_partlist_review.tools import ToolEntry, load_tool, tool_ids

if TYPE_CHECKING:
    from pathlib import Path


@dataclass(frozen=True)
class Member:
    """The scope of one tool within a comparison."""

    tool: str
    role: str
    review_url: str | None
    chapters: tuple[str, ...]
    runs: tuple[str, ...]


@dataclass(frozen=True)
class ComparisonSet:
    """One question, with its members and ordered chapters."""

    id: str
    title: str
    question: str
    is_default: bool
    chapters: tuple[str, ...]
    members: tuple[Member, ...]

    def pairs(self) -> set[tuple[str, str]]:
        """Return the tool and run keys included in this comparison."""
        return {(m.tool, run) for m in self.members for run in m.runs}


@dataclass(frozen=True)
class Registry:
    """The complete registry before any host or job filters."""

    partlist: Partlist
    entries: tuple[ToolEntry, ...]
    sets: tuple[ComparisonSet, ...]

    def select(self, name: str | None = None) -> tuple[tuple[ToolEntry, Run], ...]:
        """Select the default, a named set or the union, in tool and run order."""
        selected = [
            s for s in self.sets if name in ("all", s.id) or (name is None and s.is_default)
        ]
        if not selected:
            msg = f"unknown comparison set {name!r}"
            raise QpdaError(msg)
        keys = {pair for s in selected for pair in s.pairs()}
        return tuple(
            (entry, run)
            for entry in self.entries
            for run in self.partlist.runs
            if (entry.tool, run.id) in keys
        )


def _member(
    entry: ToolEntry, role: str, url: str, chapters: tuple[str, ...], book: Partlist
) -> Member:
    chosen = tuple(c for c in chapters if c in entry.chapters)
    if not chosen:
        msg = f"config/set_tools.tsv: {entry.tool} has no applicable chapter in {chapters}"
        raise QpdaError(msg)
    return Member(
        entry.tool,
        role,
        url or None,
        chosen,
        tuple(r.id for r in book.runs if r.chapter.id in chosen),
    )


def load_registry(root: Path) -> Registry:
    """Validate membership against the active YAML entries and resolve the chapter intersections."""
    book = load_partlist(root)
    entries = {tool: load_tool(root, tool, book=book) for tool in tool_ids(root)}
    tables = {t.name: t.rows for t in book.tables}
    roster = tables["set_tools"]
    listed = {row[1] for row in roster}
    if listed != entries.keys():
        msg = (
            f"config/set_tools.tsv: unknown or archived tools {sorted(listed - entries.keys())}, "
            f"active tools without membership {sorted(entries.keys() - listed)}"
        )
        raise QpdaError(msg)
    groups: list[ComparisonSet] = []
    for key, title, question, flag in tables["sets"]:
        chapters = tuple(c for s, c in tables["set_chapters"] if s == key)
        members = tuple(
            _member(entries[tool], role, url, chapters, book)
            for s, tool, role, url in roster
            if s == key
        )
        if not members:
            msg = f"config/sets.tsv: empty comparison set {key!r}"
            raise QpdaError(msg)
        groups.append(ComparisonSet(key, title, question, flag == "1", chapters, members))
    if not any(s.is_default for s in groups):
        msg = "config/sets.tsv: exactly one default set is required"
        raise QpdaError(msg)
    return Registry(book, tuple(entries.values()), tuple(groups))
