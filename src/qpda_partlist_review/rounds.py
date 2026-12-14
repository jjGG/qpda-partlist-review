"""Round-wide reviewer assignments and immutable per-run component pins."""

from __future__ import annotations

import fcntl
import json
import subprocess
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TYPE_CHECKING

from qpda_partlist_review.clones import Clone, clone_tool
from qpda_partlist_review.errors import QpdaError
from qpda_partlist_review.fields import (
    field,
    flag,
    mapping,
    mappings,
    optional_text,
    read_yaml,
    text,
    unique,
)
from qpda_partlist_review.reports import SHA
from qpda_partlist_review.runinfo import model_slug
from qpda_partlist_review.sets import load_registry

if TYPE_CHECKING:
    from collections.abc import Generator

ROUND = "reviews/round.json"


@dataclass(frozen=True)
class Identity:
    """A primary reviewer and the label of its assigned checker."""

    harness: str
    model: str
    effort: str | None
    adversary: str | None
    primary: bool = True

    @property
    def label(self) -> str:
        """Return the folder identifier shared by the grid and runner."""
        return f"{self.harness}-{model_slug(self.model)}"


@dataclass(frozen=True)
class Round:
    """The intended roster and resolved versions, independent of set membership."""

    reviewers: dict[str, Identity]
    pins: dict[str, tuple[Clone, ...]]

    def commits(self) -> dict[tuple[str, str], str]:
        """Return one resolved commit per repository and requested version."""
        return {(c.repository, c.version): c.commit for cs in self.pins.values() for c in cs}


def _roster(root: Path, labels: tuple[str, ...]) -> dict[str, Identity]:
    path = root / "config/review-grid.yaml"
    grid = mapping(read_yaml(path), str(path))
    members = [
        Identity(
            text(row, "harness", at), text(row, "model", at), optional_text(row, "effort", at), None
        )
        for row, at in mappings(grid, "models", str(path))
    ]
    unique([m.label for m in members], "reviewer label", str(path))
    selected = [m for m in members if not labels or m.label in labels]
    if not selected or (set(labels) - {m.label for m in selected}):
        msg = f"{path}: unknown or empty reviewer selection {labels}"
        raise QpdaError(msg)
    checks = grid.get("adversary") and len(members) > 1
    return {
        m.label: Identity(
            m.harness,
            m.model,
            m.effort,
            members[(members.index(m) + 1) % len(members)].label if checks else None,
            m in selected,
        )
        for m in members
    }


def read_round(path: Path) -> Round:
    """Read the frozen reviewer list and the resolved components for each tool/run."""
    at = str(path)
    data = mapping(read_yaml(path), at)
    roster: list[Identity] = []
    for value, where in mappings(data, "reviewers", at):
        reviewer = Identity(
            text(value, "harness", where),
            text(value, "model", where),
            optional_text(value, "effort", where),
            optional_text(value, "adversary", where),
            flag(value, "primary", where),
        )
        roster.append(reviewer)
    unique([r.label for r in roster], "reviewer label", at)
    reviewers = {r.label: r for r in roster}
    if not any(r.primary for r in roster) or any(
        r.adversary and r.adversary not in reviewers for r in roster
    ):
        msg = f"{path}: invalid reviewer assignments"
        raise QpdaError(msg)
    pins = mapping(field(data, "pins", at), at)
    parsed = Round(
        reviewers,
        {
            key: tuple(
                Clone(
                    text(c, "name", loc),
                    text(c, "repository", loc),
                    text(c, "version", loc),
                    text(c, "commit", loc),
                )
                for c, loc in mappings(pins, key, at)
            )
            for key in pins
        },
    )
    return _validated(parsed)


def load_round(root: Path) -> Round:
    """Return the recorded round or an unsaved roster with no trusted pins."""
    path = root / ROUND
    return read_round(path) if path.is_file() else Round(_roster(root, ()), {})


def merge_rounds(first: Round, second: Round) -> Round:
    """Merge compatible additions, rejecting changes to any previously resolved version."""
    if first.reviewers != second.reviewers:
        msg = "Round reviewer assignments conflict"
        raise QpdaError(msg)
    for key in first.pins.keys() & second.pins.keys():
        if first.pins[key] != second.pins[key]:
            msg = f"Conflicting component pins for {key}"
            raise QpdaError(msg)
    return _validated(Round(first.reviewers, first.pins | second.pins))


def _validated(manifest: Round) -> Round:
    known: dict[tuple[str, str], str] = {}
    for components in manifest.pins.values():
        for c in components:
            commit = known.setdefault((c.repository, c.version), c.commit)
            if (
                not SHA.fullmatch(c.commit)
                or commit != c.commit
                or (SHA.fullmatch(c.version) and c.version != commit)
            ):
                msg = f"Invalid or conflicting commit for {c.repository} at {c.version}"
                raise QpdaError(msg)
    return manifest


def _save(path: Path, manifest: Round) -> None:
    data = {
        "reviewers": [asdict(m) for m in manifest.reviewers.values()],
        "pins": {k: [asdict(c) for c in v] for k, v in sorted(manifest.pins.items())},
    }
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


@contextmanager
def _locked(root: Path) -> Generator[Path]:
    path = root / ROUND
    path.parent.mkdir(parents=True, exist_ok=True)
    with (path.parent / ".round.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield path


def record_pins(
    root: Path, pins: dict[str, tuple[Clone, ...]], labels: tuple[str, ...] = ()
) -> None:
    """Append verified inputs atomically, including when workers start concurrently."""
    with _locked(root) as path:
        current = load_round(root)
        roster = _roster(root, labels) if labels else current.reviewers
        if not path.exists():
            current = Round(roster, {})
        _save(path, merge_rounds(current, Round(roster, pins)))


def prepare_round(root: Path, labels: tuple[str, ...] = (), *, set_id: str | None = None) -> None:
    """Resolve the selected runs once using trusted checkouts for tag versions."""
    current = load_round(root)
    known = current.commits()
    pins: dict[str, tuple[Clone, ...]] = {}
    for entry, run in load_registry(root).select(set_id or "all"):
        selected: list[Clone] = []
        for c in entry.components_for(run):
            key = (c.repository, c.version)
            if key not in known:
                known[key] = (
                    c.version
                    if SHA.fullmatch(c.version)
                    else clone_tool(root, entry.tool, (c,))[0].commit
                )
            selected.append(Clone(c.name, c.repository, c.version, known[key]))
        pins[f"{entry.tool}/{run.id}"] = tuple(selected)
    record_pins(root, pins, labels)


def _rsync(*args: str) -> None:
    result = subprocess.run(["rsync", "-a", *args], check=False)  # noqa: S603, S607 (fixed rsync invocation, no shell)
    if result.returncode:
        msg = f"Round sync failed with status {result.returncode}"
        raise QpdaError(msg)


def sync_round(root: Path, target: str) -> None:
    """Compare both manifests before exchanging evidence without overwriting existing files."""
    other = target.rstrip("/") + "/reviews/"
    local = f"{root}/reviews/"
    with _locked(root) as path, TemporaryDirectory() as folder:
        remote = Path(folder) / path.name
        _rsync("--include=round.json", "--exclude=*", "--", other, folder + "/")
        current = load_round(root)
        if remote.is_file():
            incoming = read_round(remote)
            current = merge_rounds(
                current if path.exists() else Round(incoming.reviewers, {}), incoming
            )
        _save(path, current)
        _rsync("--", str(path), other)
        for source, dest in ((local, other), (other, local)):
            _rsync(
                "--exclude=/round.*",
                "--exclude=/.round.lock",
                "--ignore-existing",
                "--",
                source,
                dest,
            )
