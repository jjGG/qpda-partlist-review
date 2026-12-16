"""The chapters of standards, their sections, the feature rows and the runs.

They are the tables in ``config/``, declared in ``config/schema.sql``, and the manifest naming
the pinned rOpenSci standards and the PSI vocabularies.

Every table is loaded into an in-memory SQLite database built from the schema, so its keys,
foreign keys and allowed values are checked where they are declared.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from typing import TYPE_CHECKING

from qpda_partlist_review.errors import QpdaError
from qpda_partlist_review.fields import integer, mapping, read_tsv, read_yaml, text, texts
from qpda_partlist_review.vocabulary import (
    TermReference,
    Vocabulary,
    load_vocabularies,
    term_reference,
)

if TYPE_CHECKING:
    from pathlib import Path

SOURCES_FILE = "config/sources.yaml"
"""Pinned standards and vocabulary sources, relative to the repository root."""

SOURCES_SCHEMA = 4
"""Schema version of the shared sources file."""

SCHEMA_FILE = "config/schema.sql"
"""Declaration of the tables: one ``CREATE TABLE`` per file ``config/<table>.tsv``."""

CONFIG_DIR = "config"
"""Folder of the tables, relative to the repository root."""


@dataclass(frozen=True)
class Table:
    """One table as its file holds it: ``rows[n]`` is line n + 2 of ``path``."""

    name: str
    path: str
    columns: tuple[str, ...]
    rows: tuple[tuple[str, ...], ...]


@dataclass(frozen=True)
class Standard:
    """One standard a review judges with Y, N or NA; its text is at ``location``.

    ``location`` is the standard's line in our version of its chapter, e.g.
    ``config/standards/general.md#L60``.
    """

    code: str
    section: str
    label: str
    location: str

    def path(self) -> str:
        """Return the file of the standard's text, relative to the repository root."""
        return self.location.split("#", 1)[0]

    def line(self) -> int:
        """Return the line of the standard's entry in its file."""
        return int(self.location.rsplit("#L", 1)[1])


@dataclass(frozen=True)
class Feature:
    """One feature row of a section; ``prepaired_row`` names the matching PrePAIReD table row."""

    id: str
    label: str
    description: str | None
    prepaired_row: str | None
    feature_class: str
    """``standard``, ``disputed`` or ``unsafe``; ``class`` in the features table."""
    caution: str | None
    """Why the method is disputed or unsafe; required exactly for those classes."""
    references: tuple[str, ...]
    """DOIs behind the caution."""
    psi_terms: tuple[TermReference, ...]


@dataclass(frozen=True)
class Section:
    """One numbered section of a chapter, such as G2 or QP3, with its standards and features."""

    id: str
    chapter: str
    title: str
    location: str
    """The line of the section's ``###`` heading in its chapter document."""
    standards: tuple[Standard, ...]
    features: tuple[Feature, ...]

    def line(self) -> int:
        """Return the line of the section's heading in its chapter document."""
        return int(self.location.rsplit("#L", 1)[1])


@dataclass(frozen=True)
class Chapter:
    """One chapter of standards from rOpenSci or QPDA."""

    id: str
    title: str
    short_title: str
    prefix: str
    """The letters that start the chapter's section ids and standard codes, e.g. ``G``."""
    source: str
    """``rOpenSci`` or ``QPDA``, for citation."""
    location: str
    """The line of the chapter's ``##`` heading in its document."""
    sections: tuple[Section, ...]

    def path(self) -> str:
        """Return the chapter document, relative to the repository root."""
        return self.location.split("#", 1)[0]


@dataclass(frozen=True)
class Run:
    """One run: a set of sections of one chapter, reviewed in one agent session."""

    id: str
    chapter: Chapter
    title: str
    sections: tuple[Section, ...]

    def section_ids(self) -> tuple[str, ...]:
        """Return the ids of the run's sections in chapter order."""
        return tuple(section.id for section in self.sections)

    def standards(self) -> tuple[Standard, ...]:
        """Return the standards of the run's sections in chapter order."""
        return tuple(standard for section in self.sections for standard in section.standards)

    def standard_codes(self) -> tuple[str, ...]:
        """Return the codes of the run's standards in chapter order."""
        return tuple(standard.code for standard in self.standards())

    def features(self) -> tuple[Feature, ...]:
        """Return the feature rows of the run's sections in table order."""
        return tuple(feature for section in self.sections for feature in section.features)

    def feature_labels(self) -> tuple[str, ...]:
        """Return the labels of the run's feature rows in table order."""
        return tuple(feature.label for feature in self.features())


@dataclass(frozen=True)
class StandardsSource:
    """Where the vendored rOpenSci standards text comes from."""

    repository: str
    commit: str
    licence: str
    files: tuple[str, ...]


@dataclass(frozen=True)
class Partlist:
    """The chapters, their sections and standards, the feature rows and the runs."""

    standards_source: StandardsSource
    chapters: tuple[Chapter, ...]
    runs: tuple[Run, ...]
    tables: tuple[Table, ...]
    """Every table as its file holds it, in the order of ``SCHEMA_FILE``."""
    vocabularies: tuple[Vocabulary, ...] = ()
    catalogue: tuple[Feature, ...] = ()

    def sections(self) -> tuple[Section, ...]:
        """Return every section in chapter order."""
        return tuple(section for chapter in self.chapters for section in chapter.sections)

    def standards(self) -> tuple[Standard, ...]:
        """Return every standard in chapter order."""
        return tuple(standard for section in self.sections() for standard in section.standards)

    def chapter(self, chapter_id: str) -> Chapter:
        """Return the chapter with id ``chapter_id``.

        Raises:
            QpdaError: If there is no such chapter.
        """
        for chapter in self.chapters:
            if chapter.id == chapter_id:
                return chapter
        known = ", ".join(chapter.id for chapter in self.chapters)
        msg = f"unknown chapter {chapter_id!r}; {CONFIG_DIR}/chapters.tsv has: {known}"
        raise QpdaError(msg)

    def run_ids(self) -> tuple[str, ...]:
        """Return the run ids in table order."""
        return tuple(run.id for run in self.runs)

    def run(self, run_id: str) -> Run:
        """Return the run with id ``run_id``.

        Raises:
            QpdaError: If there is no such run.
        """
        for run in self.runs:
            if run.id == run_id:
                return run
        known = ", ".join(self.run_ids())
        msg = f"unknown run {run_id!r}; {CONFIG_DIR}/runs.tsv has: {known}"
        raise QpdaError(msg)


def find_root(start: Path) -> Path:
    """Return the nearest directory at or above ``start`` that contains the manifest.

    Raises:
        QpdaError: If no such directory exists.
    """
    start = start.resolve()
    for directory in (start, *start.parents):
        if (directory / SOURCES_FILE).is_file():
            return directory
    msg = f"no {SOURCES_FILE} in {start} or any parent; pass --root"
    raise QpdaError(msg)


def load_partlist(root: Path) -> Partlist:
    """Read and validate the manifest and the tables.

    Args:
        root: Repository root.

    Returns:
        The chapters, runs and feature rows.

    Raises:
        QpdaError: If a file is missing or invalid, a row breaks a key, a foreign key or an
            allowed value declared in ``SCHEMA_FILE`` or names an unknown PSI term, a standard's
            code does not start with its section id, or a run is not one chapter's sections.
    """
    where = SOURCES_FILE
    manifest = root / SOURCES_FILE
    data = mapping(read_yaml(manifest), where)
    if integer(data, "schema", where) != SOURCES_SCHEMA:
        msg = f"{where}: unsupported schema {data['schema']!r}; expected {SOURCES_SCHEMA}"
        raise QpdaError(msg)
    source = mapping(data.get("standards_source"), f"{where}.standards_source")
    standards_source = StandardsSource(
        repository=text(source, "repository", f"{where}.standards_source"),
        commit=text(source, "commit", f"{where}.standards_source"),
        licence=text(source, "licence", f"{where}.standards_source"),
        files=texts(source, "files", f"{where}.standards_source"),
    )
    tables = load_tables(root)
    rows = {table.name: _records(table) for table in tables}
    vocabularies = load_vocabularies(data, manifest)
    features = _features(rows, vocabularies)
    standards: dict[str, list[Standard]] = {}
    for row, where in rows["standards"]:
        if row["code"].split(".", 1)[0] != row["section"]:
            msg = f"{where}: {row['code']} is not a standard of section {row['section']}"
            raise QpdaError(msg)
        standards.setdefault(row["section"], []).append(_standard(row))
    sections: dict[str, list[Section]] = {}
    for row, _ in rows["sections"]:
        section = Section(
            id=row["id"],
            chapter=row["chapter"],
            title=row["title"],
            location=row["location"],
            standards=tuple(standards.get(row["id"], ())),
            features=features.get(row["id"], ()),
        )
        sections.setdefault(row["chapter"], []).append(section)
    chapters = {
        row["id"]: Chapter(
            id=row["id"],
            title=row["title"],
            short_title=row["short_title"],
            prefix=row["prefix"],
            source=row["source"],
            location=row["location"],
            sections=tuple(sections.get(row["id"], ())),
        )
        for row, _ in rows["chapters"]
    }
    return Partlist(
        standards_source=standards_source,
        chapters=tuple(chapters.values()),
        runs=_runs(rows, chapters),
        tables=tables,
        vocabularies=tuple(vocabularies.values()),
        catalogue=tuple(f for group in features.values() for f in group),
    )


def _runs(
    rows: dict[str, list[tuple[dict[str, str], str]]], chapters: dict[str, Chapter]
) -> tuple[Run, ...]:
    """Return the runs, each with its sections; every section is in one run of its chapter."""
    by_id = {section.id: section for chapter in chapters.values() for section in chapter.sections}
    members: dict[str, list[str]] = {}
    chapter_of = {row["id"]: row["chapter"] for row, _ in rows["runs"]}
    for row, where in rows["run_sections"]:
        section = by_id[row["section"]]
        if section.chapter != chapter_of[row["run"]]:
            msg = (
                f"{where}: section {section.id} is in chapter {section.chapter}, "
                f"not in run {row['run']}'s chapter {chapter_of[row['run']]}"
            )
            raise QpdaError(msg)
        members.setdefault(row["run"], []).append(section.id)
    covered = {section for ids in members.values() for section in ids}
    for row, where in rows["sections"]:
        if row["id"] not in covered:
            msg = f"{where}: section {row['id']} is in no run of run_sections.tsv"
            raise QpdaError(msg)
    runs: list[Run] = []
    for row, where in rows["runs"]:
        run = Run(
            id=row["id"],
            chapter=chapters[row["chapter"]],
            title=row["title"],
            sections=tuple(
                section
                for section in chapters[row["chapter"]].sections
                if section.id in members.get(row["id"], ())
            ),
        )
        labels = run.feature_labels()
        repeated = sorted({label for label in labels if labels.count(label) > 1})
        if repeated:
            msg = f"{where}: feature labels repeat across its sections: {repeated}"
            raise QpdaError(msg)
        runs.append(run)
    return tuple(runs)


def load_tables(root: Path) -> tuple[Table, ...]:
    """Load every table of ``SCHEMA_FILE`` from its file and check it against the declaration.

    Args:
        root: Repository root.

    Returns:
        The tables in the order of the schema, each as its file holds it.

    Raises:
        QpdaError: If the schema or a file is missing, a header differs from the declared
            columns, or a row breaks a constraint; the message names the file and line.
    """
    schema = root / SCHEMA_FILE
    if not schema.is_file():
        msg = f"{schema}: file not found"
        raise QpdaError(msg)
    database = sqlite3.connect(":memory:")
    try:
        database.executescript(schema.read_text(encoding="utf-8"))
        tables = tuple(_load_table(root, database, name) for name in _table_names(database))
        _check_foreign_keys(root, database)
    finally:
        database.close()
    return tables


def _table_names(database: sqlite3.Connection) -> list[str]:
    query = "SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY rowid"
    return [str(name) for (name,) in database.execute(query)]


def _load_table(root: Path, database: sqlite3.Connection, name: str) -> Table:
    columns = tuple(str(row[1]) for row in database.execute(f'PRAGMA table_info("{name}")'))
    path = f"{CONFIG_DIR}/{name}.tsv"
    rows = read_tsv(root / path, columns)
    insert = f'INSERT INTO "{name}" VALUES ({", ".join("?" * len(columns))})'  # noqa: S608 (identifiers from the database's own schema)
    for row, where in rows:
        try:
            database.execute(insert, [row[column] or None for column in columns])
        except sqlite3.IntegrityError as error:
            msg = f"{where}: {error}"
            raise QpdaError(msg) from None
    return Table(name, path, columns, tuple(tuple(row[c] for c in columns) for row, _ in rows))


def _check_foreign_keys(root: Path, database: sqlite3.Connection) -> None:
    violation = database.execute("PRAGMA foreign_key_check").fetchone()
    if violation is None:
        return
    table, rowid, parent, key = violation
    column = next(
        str(row[3])
        for row in database.execute(f'PRAGMA foreign_key_list("{table}")')
        if row[0] == key
    )
    query = f'SELECT "{column}" FROM "{table}" WHERE rowid = ?'  # noqa: S608 (schema identifiers)
    (value,) = database.execute(query, (rowid,)).fetchone()
    path = root / CONFIG_DIR / f"{table}.tsv"
    msg = f"{path}:{rowid + 1}: {column} {value!r} is not in {parent}"
    raise QpdaError(msg)


def _records(table: Table) -> list[tuple[dict[str, str], str]]:
    """Return each row as a mapping from column to cell, with its ``path:line`` label."""
    return [
        (dict(zip(table.columns, cells, strict=True)), f"{table.path}:{number}")
        for number, cells in enumerate(table.rows, start=2)
    ]


def _list(cell: str) -> tuple[str, ...]:
    """Return the items of a cell that lists several, separated by semicolons."""
    return tuple(item.strip() for item in cell.split(";") if item.strip())


def _standard(row: dict[str, str]) -> Standard:
    return Standard(row["code"], row["section"], row["label"], row["location"])


def _features(
    rows: dict[str, list[tuple[dict[str, str], str]]], vocabularies: dict[str, Vocabulary]
) -> dict[str, tuple[Feature, ...]]:
    """Return the feature rows by section id, each with its PSI term links."""
    links: dict[str, list[TermReference]] = {}
    for link, where in rows["feature_terms"]:
        links.setdefault(link["feature"], []).append(term_reference(link, where, vocabularies))
    features: dict[str, list[Feature]] = {}
    for row, _ in rows["features"]:
        feature = Feature(
            id=row["id"],
            label=row["label"],
            description=row["description"] or None,
            prepaired_row=row["prepaired_row"] or None,
            feature_class=row["class"],
            caution=row["caution"] or None,
            references=_list(row["references"]),
            psi_terms=tuple(links.get(row["id"], ())),
        )
        features.setdefault(row["section"], []).append(feature)
    return {section: tuple(items) for section, items in features.items()}
