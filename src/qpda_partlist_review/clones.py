"""Clones of the reviewed tools' components, made once before a review grid.

``qpdac clone <tool>`` checks out each component of a tool entry at its pinned version into
``clones/<tool>/<component>/`` and records the commit in ``clones/<tool>/clones.json``. Every
run of the tool then gets a read-only copy of the working trees it reviews; the agent clones
nothing and needs no network.
"""

from __future__ import annotations

import fcntl
import json
import os
import shutil
import stat
import subprocess
from dataclasses import asdict, dataclass
from pathlib import Path

from qpda_partlist_review.errors import QpdaError
from qpda_partlist_review.fields import mapping, mappings, read_yaml, text
from qpda_partlist_review.tools import Component, load_tool

CLONES_DIR = "clones"
"""Folder of the clones, relative to the repository root; not committed."""

CLONE_RECORD = "clones.json"
"""File in ``clones/<tool>/`` recording each component's repository, version and commit."""

CLONE_LOCK = ".lock"
"""File in ``clones/<tool>/`` locked while a tool's clones change, so parallel runs wait."""

SOURCE_DIR = "src"
"""Folder of the read-only copies in a run directory."""


@dataclass(frozen=True)
class Clone:
    """One component checked out at its pinned version."""

    name: str
    repository: str
    version: str
    commit: str
    """Full commit SHA the version resolved to."""


def clone_tool(
    root: Path,
    tool: str,
    components: tuple[Component, ...],
    *,
    commits: dict[tuple[str, str], str] | None = None,
) -> tuple[Clone, ...]:
    """Check out components of a tool at their pinned versions, once.

    A component whose clone already records the tool entry's repository and version is kept;
    any other is cloned again. The tool's clones are locked meanwhile, so runs in parallel
    wait for each other instead of cloning the same component twice.

    Args:
        root: Repository root.
        tool: Tool id.
        components: The components to check out, from the tool entry.
        commits: Versions already resolved by the round, including on other hosts.

    Returns:
        The clones of ``components``, in the same order.

    Raises:
        QpdaError: If the tool entry is invalid or a clone fails.
    """
    folder = root / CLONES_DIR / tool
    folder.mkdir(parents=True, exist_ok=True)
    with (folder / CLONE_LOCK).open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        recorded = {clone.name: clone for clone in _read_record(folder)}
        for component in components:
            target = folder / component.name
            kept = recorded.get(component.name)
            resolved = (commits or {}).get((component.repository, component.version))
            if (
                kept is not None
                and _pinned(kept, component)
                and target.is_dir()
                and resolved in (None, kept.commit)
            ):
                continue
            if target.exists():
                shutil.rmtree(target)
            recorded[component.name] = _clone(component, target, resolved or component.version)
        names = [component.name for component in load_tool(root, tool).components]
        record = {
            "tool": tool,
            "components": [asdict(recorded[name]) for name in names if name in recorded],
        }
        (folder / CLONE_RECORD).write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    return tuple(recorded[component.name] for component in components)


def load_clones(root: Path, tool: str, components: tuple[Component, ...]) -> tuple[Clone, ...]:
    """Return the clones of ``components``, checked against their pins in the tool entry.

    Raises:
        QpdaError: If the tool has no clones yet, or a clone is missing or at another version.
    """
    folder = root / CLONES_DIR / tool
    if not (folder / CLONE_RECORD).is_file():
        msg = f"{folder / CLONE_RECORD}: not found; run `qpdac clone {tool}`"
        raise QpdaError(msg)
    recorded = {clone.name: clone for clone in _read_record(folder)}
    clones: list[Clone] = []
    for component in components:
        clone = recorded.get(component.name)
        if clone is None or not _pinned(clone, component) or not (folder / clone.name).is_dir():
            msg = (
                f"{folder}: no clone of {component.name} at {component.version}; "
                f"run `qpdac clone {tool}`"
            )
            raise QpdaError(msg)
        clones.append(clone)
    return tuple(clones)


def copy_sources(root: Path, tool: str, clones: tuple[Clone, ...], run_dir: Path) -> None:
    """Copy the working tree of each clone, without ``.git``, into ``<run_dir>/src/<name>``.

    The copies are made read-only, so the agent cannot change the code it reviews.
    """
    for clone in clones:
        target = run_dir / SOURCE_DIR / clone.name
        shutil.copytree(
            root / CLONES_DIR / tool / clone.name,
            target,
            symlinks=True,
            ignore=shutil.ignore_patterns(".git"),
        )
        _make_read_only(target)


def _pinned(clone: Clone, component: Component) -> bool:
    return (clone.repository, clone.version) == (component.repository, component.version)


def _clone(component: Component, target: Path, revision: str) -> Clone:
    target.mkdir(parents=True)
    _git(target, "init", "-q")
    _git(target, "fetch", "-q", "--depth", "1", "--", component.repository, revision)
    _git(target, "checkout", "-q", "--detach", "FETCH_HEAD")
    commit = _git(target, "rev-parse", "HEAD")
    return Clone(component.name, component.repository, component.version, commit)


def _git(folder: Path, *arguments: str) -> str:
    try:
        completed = subprocess.run(  # noqa: S603 (argument list, no shell)
            ["git", "-C", str(folder), *arguments],  # noqa: S607 (argument list, no shell)
            capture_output=True,
            text=True,
            check=False,
            stdin=subprocess.DEVNULL,
            env=os.environ | {"GIT_TERMINAL_PROMPT": "0"},
        )
    except FileNotFoundError as error:
        msg = "git: not found on PATH"
        raise QpdaError(msg) from error
    if completed.returncode != 0:
        msg = f"git {' '.join(arguments)} in {folder}: {completed.stderr.strip()}"
        raise QpdaError(msg)
    return completed.stdout.strip()


def _read_record(folder: Path) -> list[Clone]:
    path = folder / CLONE_RECORD
    if not path.is_file():
        return []
    where = str(path)
    data = mapping(read_yaml(path), where)
    return [
        Clone(
            text(item, "name", label),
            text(item, "repository", label),
            text(item, "version", label),
            text(item, "commit", label),
        )
        for item, label in mappings(data, "components", where)
    ]


def _make_read_only(folder: Path) -> None:
    for directory, _, files in os.walk(folder, topdown=False):
        for name in files:
            path = Path(directory) / name
            if not path.is_symlink():
                path.chmod(path.stat().st_mode & ~(stat.S_IWUSR | stat.S_IWGRP | stat.S_IWOTH))
        Path(directory).chmod(stat.S_IRUSR | stat.S_IXUSR | stat.S_IRGRP | stat.S_IXGRP)
