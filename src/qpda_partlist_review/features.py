"""Independent, unscored inventory of the public capabilities of a pinned tool."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING
from urllib.parse import unquote

from qpda_partlist_review.check import FEATURES_FILE, check_prompt
from qpda_partlist_review.clones import Clone
from qpda_partlist_review.errors import QpdaError
from qpda_partlist_review.fields import one_of, unique
from qpda_partlist_review.prompts import components_block
from qpda_partlist_review.reports import SHA
from qpda_partlist_review.rounds import load_round
from qpda_partlist_review.runinfo import load_run_info
from qpda_partlist_review.sets import load_registry

if TYPE_CHECKING:
    from qpda_partlist_review.partlist import Feature, Partlist
    from qpda_partlist_review.rounds import Identity, Round
    from qpda_partlist_review.sets import ComparisonSet
    from qpda_partlist_review.tools import ToolEntry

type Row = dict[str, str]
type Tables = dict[str, list[Row]]

_HEADER_LINES = 2
_COLUMNS = {
    "public_api": ("component", "language", "interface", "clarity", "call", "evidence"),
    "features": ("id", "status", "call", "note", "evidence"),
    "new_features": ("label", "scope", "call", "evidence", "difference"),
}
_LINK = re.compile(r"([^#?]+)#L([1-9]\d*)(?:-L([1-9]\d*))?")


@dataclass(frozen=True)
class Scan:
    """The exact inputs shared by the reviewers of one tool in one set."""

    set_id: str
    entry: ToolEntry
    pins: tuple[Clone, ...]
    rows: tuple[Feature, ...]
    prompt: str

    @property
    def folder(self) -> Path:
        """Version each scan by its rendered task, pins, skill and requested rows."""
        revision = hashlib.sha256(self.prompt.encode()).hexdigest()[:20]
        return Path("reviews") / self.entry.tool / "features" / self.set_id / revision

    def read(self, folder: Path, reviewer: Identity) -> Tables:
        """Recheck identity, saved prompt and actual session before reusing a scan."""
        info = load_run_info(folder)
        if not info or (info.harness, info.model, info.effort, info.prompt_check) != (
            reviewer.harness,
            reviewer.model,
            reviewer.effort,
            "passed",
        ):
            msg = f"{folder}: missing or mismatched scan record"
            raise QpdaError(msg)
        result = check_prompt(folder)
        if not result.passed or result.expected != self.prompt.strip():
            msg = f"{folder}: feature scan prompt mismatch"
            raise QpdaError(msg)
        return validate_scan(self, folder / FEATURES_FILE)


@dataclass(frozen=True)
class ScanResult:
    """A complete scan for this revision, kept separate from scored review runs."""

    set_id: str
    tool: str
    label: str
    report: str
    tables: Tables


def completed_scans(
    root: Path, groups: tuple[ComparisonSet, ...], manifest: Round
) -> list[ScanResult]:
    """Use only current, verified scans. Ignore partial writes and older input revisions."""
    results: list[ScanResult] = []
    for group in groups:
        tools = [
            member.tool
            for member in group.members
            if (root / "reviews" / member.tool / "features" / group.id).is_dir()
        ]
        if not tools:
            continue
        for task in scan_tasks(root, group.id, tools):
            for label, reviewer in manifest.reviewers.items():
                folder = task.folder / label
                if reviewer.primary and (root / folder / "run.json").is_file():
                    tables = task.read(root / folder, reviewer)
                    results.append(
                        ScanResult(
                            group.id,
                            task.entry.tool,
                            label,
                            (folder / FEATURES_FILE).as_posix(),
                            tables,
                        )
                    )
    return results


def feature_scope(book: Partlist, set_id: str) -> dict[str, list[str]]:
    """Map shared IDs to the selected specialist tools. An empty list means all members."""
    links = next(t for t in book.tables if t.name == "set_features")
    result: dict[str, list[str]] = {}
    for group, tool, feature in links.rows:
        if group == set_id:
            result.setdefault(feature, []).append(tool)
    return {key: [] if "" in tools else tools for key, tools in result.items()}


def _pins(entry: ToolEntry, manifest: Round) -> tuple[Clone, ...]:
    resolved = manifest.commits()
    pins: list[Clone] = []
    for component in entry.components:
        commit = resolved.get((component.repository, component.version), component.version)
        if not SHA.fullmatch(commit):
            msg = f"Unresolved tag for {entry.tool}/{component.name}. Run qpdac prepare-round."
            raise QpdaError(msg)
        pins.append(Clone(component.name, component.repository, component.version, commit))
    return tuple(pins)


def _definition(row: Feature) -> str:
    terms = [f"{t.snapshot}/{t.term.id} ({t.relation}) {t.term.label}" for t in row.psi_terms]
    return " ".join(filter(None, [f"- {row.id}: {row.label}.", row.description, *terms]))


def _skill(root: Path, entry: ToolEntry) -> str:
    source = root / "skills/qpdac-feature-scan/SKILL.md"
    content = source.read_text(encoding="utf-8").split("\n---\n", 1)[1]
    languages = {c.language for c in entry.components}
    for language in {"Python", "R"} - languages:
        content = re.sub(rf"### {language}\n.*?(?=^##)", "", content, flags=re.M | re.S)
    return content.strip().replace("{tool}", entry.tool)


def scan_tasks(root: Path, set_id: str, tools: list[str]) -> list[Scan]:
    """Render a separate task for every selected member, including empty catalogues."""
    registry = load_registry(root)
    if set_id == "all":
        msg = "Choose one comparison set per feature scan"
        raise QpdaError(msg)
    registry.select(set_id)
    group = next(s for s in registry.sets if s.id == set_id)
    members = {m.tool for m in group.members}
    scope = feature_scope(registry.partlist, set_id)
    manifest = load_round(root)
    templates = root / "prompts"
    template = templates / set_id if (templates / set_id).is_dir() else templates
    task = (template / "feature_scan.md").read_text(encoding="utf-8")
    scans: list[Scan] = []
    for entry in registry.entries:
        if entry.tool not in members or entry.tool not in tools:
            continue
        rows = tuple(
            row
            for row in registry.partlist.catalogue
            if row.id in scope and (not scope[row.id] or entry.tool in scope[row.id])
        )
        pins = _pins(entry, manifest)
        languages = ", ".join(f"{c.name} ({c.language})" for c in entry.components)
        rendered = task.format(
            tool=entry.tool,
            set_title=group.title,
            question=group.question,
            components=f"{components_block(pins)}\nLanguages: {languages}",
            feature_rows="\n".join(map(_definition, rows)) or "(none)",
        )
        prompt = f"# Task\n\n{rendered.strip()}\n\n# Rules\n\n{_skill(root, entry)}\n"
        scans.append(Scan(set_id, entry, pins, rows, prompt))
    return scans


def scan_task(root: Path, set_id: str, tool: str) -> Scan:
    """Resolve a single member before running a harness."""
    tasks = scan_tasks(root, set_id, [tool])
    if not tasks:
        msg = f"{tool} is not a member of {set_id}"
        raise QpdaError(msg)
    return tasks[0]


def _tables(scan: Scan, path: Path) -> Tables:
    """Read the three specified Markdown tables, allowing prose around them."""
    result: Tables = {}
    source = path.read_text(encoding="utf-8").strip()
    blocks = re.split(r"^## ", source, flags=re.M)
    names = [block.split("\n", 1)[0] for block in blocks[1:]]
    if names != list(_COLUMNS):
        msg = f"{path}: expected {list(_COLUMNS)} in order"
        raise QpdaError(msg)
    for block in blocks[1:]:
        title, *body = block.splitlines()
        lines = [line.strip() for line in body if line.lstrip().startswith("|")]
        columns = _COLUMNS[title]
        if (
            len(lines) < _HEADER_LINES
            or "\n".join([f"## {title}", *lines[:_HEADER_LINES]]) not in scan.prompt
        ):
            msg = f"{path}: invalid {title} table header"
            raise QpdaError(msg)
        result[title] = []
        for line in lines[2:]:
            cells = [
                cell.strip().replace(r"\|", "|")
                for cell in re.split(r"(?<!\\)\|", line.removeprefix("|").removesuffix("|"))
            ]
            if len(cells) != len(columns):
                msg = f"{path}: invalid {title} row {line}"
                raise QpdaError(msg)
            result[title].append(dict(zip(columns, cells, strict=True)))
    return result


def _check_link(scan: Scan, url: str, source: Path | None) -> None:
    for pin in scan.pins:
        prefix = f"{pin.repository.rstrip('/').removesuffix('.git')}/blob/{pin.commit}/"
        match = _LINK.fullmatch(url.removeprefix(prefix)) if url.startswith(prefix) else None
        if not match:
            continue
        name, start, end = match.groups()
        relative = Path(unquote(name))
        last = int(end or start)
        if relative.is_absolute() or ".." in relative.parts or last < int(start):
            break
        if source is None:
            return
        folder = source / pin.name
        file = folder / relative
        if file.resolve().is_relative_to(folder.resolve()) and file.is_file():
            with file.open("rb") as stream:
                if sum(1 for _ in stream) >= last:
                    return
        break
    msg = f"Invalid pinned feature evidence or line range: {url}"
    raise QpdaError(msg)


def _evidence(scan: Scan, row: Row, source: Path | None, count: int) -> None:
    links = row["evidence"].split()
    if len(set(links)) < count:
        msg = f"Expected {count} evidence links in {row}"
        raise QpdaError(msg)
    for url in links:
        _check_link(scan, url, source)


def _interfaces(scan: Scan, rows: list[Row], source: Path | None) -> None:
    components = {(c.name, c.language) for c in scan.entry.components}
    seen: set[tuple[str, str]] = set()
    for row in rows:
        key = row["component"], row["language"]
        route = one_of(row["interface"].lower(), ("library", "cli", "gui"), "interface")
        row["interface"] = route if route == "library" else route.upper()
        clarity, _, reason = row["clarity"].partition(" - ")
        one_of(clarity, ("clear", "unclear", "no library API identified"), "clarity")
        if key not in components or not reason or (clarity == "clear" and not row["call"]):
            msg = f"Invalid interface or missing explanation for {key}"
            raise QpdaError(msg)
        if route == "library":
            seen.add(key)
        _evidence(scan, row, source, 1)
    if seen != components:
        msg = f"Missing library API assessment for {sorted(components - seen)}"
        raise QpdaError(msg)


def validate_scan(scan: Scan, path: Path, source: Path | None = None) -> Tables:
    """Check completeness, proposal uniqueness and citations before saving the result."""
    tables = _tables(scan, path)
    _interfaces(scan, tables["public_api"], source)
    ids = [row["id"] for row in tables["features"]]
    unique(ids, "feature ID", str(path))
    if set(ids) != {f.id for f in scan.rows}:
        msg = f"{path}: feature IDs differ from the requested IDs"
        raise QpdaError(msg)
    labels = list({f.label.casefold() for f in scan.rows})
    for row in tables["features"]:
        status = one_of(row["status"], ("found", "not found", "unclear"), "feature status")
        if status == "found" and row["call"]:
            _evidence(scan, row, source, 2)
        elif status == "unclear" and row["note"]:
            _evidence(scan, row, source, 1)
        elif status != "not found" or not row["evidence"]:
            msg = f"{path}: missing entry point, explanation or search record for {row['id']}"
            raise QpdaError(msg)
    for row in tables["new_features"]:
        if not all(row.values()):
            msg = f"{path}: incomplete proposal"
            raise QpdaError(msg)
        labels.append(row["label"].casefold())
        _evidence(scan, row, source, 2)
    unique(labels, "capability", str(path))
    return tables
