"""Targets and run arguments for workflow.smk, derived from config/ and tools/*.yaml."""

from __future__ import annotations

import fcntl
import json
import re
import shutil
import sys
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TYPE_CHECKING, Any

from qpda_partlist_review.assemble import has_evidence, load_comparison
from qpda_partlist_review.errors import QpdaError
from qpda_partlist_review.feature_checks import feature_check
from qpda_partlist_review.features import scan_tasks
from qpda_partlist_review.fields import integer, mapping, read_yaml, text
from qpda_partlist_review.rounds import ROUND, Identity, read_round
from qpda_partlist_review.runinfo import model_slug
from qpda_partlist_review.sets import load_registry

if TYPE_CHECKING:
    from collections.abc import Generator

ADVERSARY_MIN_REVIEWERS = 2
"""An adversary review needs a second reviewer to check the first."""


@dataclass(frozen=True)
class Reviewer:
    """One harness and model from the review grid."""

    harness: str
    model: str
    local_endpoint: str | None = None
    effort: str | None = None
    default_primary: bool = True

    @property
    def label(self) -> str:
        """Run-folder name, as `qpdac run` names it: ``<harness>-<model slug>``."""
        return f"{self.harness}-{model_slug(self.model)}"


@dataclass(frozen=True)
class PrimaryConfig:
    """Single-reviewer settings for a new or resumed round."""

    model: str | None
    timeout_min: int


def primary_config(root: Path, folder: Path, harness: str, requested: str | None) -> PrimaryConfig:
    """Read the project defaults, keeping a saved model fixed on resume."""
    path = root / "config" / f"{harness}.yaml"
    data = mapping(read_yaml(path), str(path))
    if unknown := data.keys() - {"model", "timeout_min"}:
        msg = f"{path}: unknown settings {sorted(unknown)}"
        raise QpdaError(msg)
    minutes = integer(data, "timeout_min", str(path))
    if minutes <= 0:
        msg = f"{path}: timeout_min must be positive"
        raise QpdaError(msg)
    value = text(data, "model", str(path))
    model = requested if requested is not None else (None if value == "ask" else value)
    if (folder / "model.txt").exists():
        msg = f"{folder} contains a pre-grid round. Keep it and choose a new --out folder."
        raise QpdaError(msg)
    if (folder / ROUND).is_file():
        saved = list(read_round(folder / ROUND).reviewers.values())
        if len(saved) != 1 or saved[0].harness != harness or saved[0].effort is not None:
            msg = f"{folder} has a different roster. Choose a new --out folder."
            raise QpdaError(msg)
        model = saved[0].model
        if requested is not None and requested != model:
            msg = f"This round uses {model}. Resume without --model or use a new output folder."
            raise QpdaError(msg)
    return PrimaryConfig(model, minutes)


@contextmanager
def primary_workspace(
    root: Path, folder: Path, reviewer: Reviewer, timeout_min: int, *, dry_run: bool
) -> Generator[Path]:
    """Give a single-reviewer grid its own round without switching the checkout's link.

    Both Snakemake and the runner read the same grid file, including on resume. Keep the
    temporary workspace inside the checkout so Git records the actual project revision.
    """
    build = root / "build"
    build.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=build) as tmp:
        work = Path(tmp)
        for name in ("workflow.smk", "skills", "tools", "prompts", "clones"):
            (work / name).symlink_to(root / name)
        (work / ".venv").symlink_to(Path(sys.executable).parent.parent)
        shutil.copytree(root / "config", work / "config")
        path = work / "config/review-grid.yaml"
        grid = mapping(read_yaml(path), str(path))
        grid.update(
            models=[{"harness": reviewer.harness, "model": reviewer.model}],
            harnesses="all",
            tools="all",
            adversary=False,
            timeout_min=timeout_min,
        )
        path.write_text(json.dumps(grid), encoding="utf-8")
        (work / "reviews").symlink_to(folder / "reviews", target_is_directory=True)
        if dry_run:
            yield work
            return
        folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        with (folder / ".lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            (folder / "reviews").mkdir(exist_ok=True)
            for name in ("logs", ".snakemake"):
                (folder / name).mkdir(exist_ok=True)
                (work / name).symlink_to(folder / name)
            (root / "clones").mkdir(exist_ok=True)
            yield work


def reviewers(config: dict[str, Any]) -> list[Reviewer]:
    """Return the reviewers in rotation order."""
    return [
        Reviewer(
            harness=m["harness"],
            model=m["model"],
            local_endpoint=m.get("local_endpoint"),
            effort=m.get("effort"),
            default_primary=m.get("default_primary", True),
        )
        for m in config["models"]
    ]


def reviewer(config: dict[str, Any], label: str) -> Reviewer:
    """Return the reviewer whose run-folder label is ``label``."""
    for candidate in reviewers(config):
        if candidate.label == label:
            return candidate
    msg = f"no model in config/review-grid.yaml has the run label {label!r}"
    raise ValueError(msg)


def runs_here(config: dict[str, Any], r: Reviewer) -> bool:
    """Return whether this machine runs ``r``: ``harnesses`` is "all" or names its harness.

    The Mac runs Codex and Claude Code with personal logins, the review host the local models;
    each sets ``harnesses`` on the command line, e.g. ``--config 'harnesses=[pi]'``.
    """
    harnesses = config.get("harnesses", "all")
    return harnesses == "all" or r.harness in harnesses


def local_label_pattern(config: dict[str, Any]) -> str:
    """Match only the reviewer labels this machine may run, even for indirect dependencies."""
    labels = (re.escape(r.label) for r in reviewers(config) if runs_here(config, r))
    return "|".join(labels) or "(?!)"


def adversary_of(config: dict[str, Any], label: str) -> Reviewer:
    """Return the next reviewer in rotation order, which checks ``label``'s reports."""
    order = reviewers(config)
    labels = [r.label for r in order]
    return order[(labels.index(label) + 1) % len(order)]


def tool_ids(root: Path, config: dict[str, Any]) -> list[str]:
    """Select each tool once for profiling."""
    return list(dict.fromkeys(tool for tool, _ in tool_runs(root, config)))


def tool_runs(root: Path, config: dict[str, Any]) -> list[tuple[str, str]]:
    """Restrict the selected pairs to the local tool filter."""
    return [
        (entry.tool, run.id)
        for entry, run in load_registry(root).select(config.get("comparison_set"))
        if config["tools"] == "all" or entry.tool in config["tools"]
    ]


def _assignments(root: Path, config: dict[str, Any]) -> dict[str, Identity]:
    """Apply the recorded roster before host filters, retaining the frozen rotation."""
    if (root / ROUND).is_file():
        return read_round(root / ROUND).reviewers
    return {
        r.label: Identity(r.harness, r.model, r.effort, adversary_of(config, r.label).label)
        for r in reviewers(config)
    }


def _matches(r: Reviewer, roster: dict[str, Identity]) -> bool:
    assigned = roster.get(r.label)
    return assigned is not None and (r.harness, r.model, r.effort) == (
        assigned.harness,
        assigned.model,
        assigned.effort,
    )


def review_targets(root: Path, config: dict[str, Any], *, default_only: bool = False) -> list[str]:
    """Return every review report the grid should produce: every run of every tool's chapters.

    Excluded sections are reviewed like any other; only the scores leave them out. Only
    reviewers this machine runs (:func:`runs_here`) count.
    """
    roster = _assignments(root, config)
    models = [
        r
        for r in reviewers(config)
        if (r.default_primary or not default_only)
        and runs_here(config, r)
        and _matches(r, roster)
        and roster[r.label].primary
    ]
    return [
        f"reviews/{tool}/{run}/{r.label}/report.md"
        for tool, run in tool_runs(root, config)
        for r in models
        if not has_evidence(root / "reviews" / tool / run / r.label)
    ]


def feature_targets(root: Path, config: dict[str, Any]) -> list[str]:
    """Run one independent session per set member and selected primary reviewer."""
    roster = _assignments(root, config)
    tools = tool_ids(root, config)
    labels = [
        r.label
        for r in reviewers(config)
        if runs_here(config, r) and _matches(r, roster) and roster[r.label].primary
    ]
    pending: list[str] = []
    for name in selected_sets(root, config.get("comparison_set")):
        for task in scan_tasks(root, name, tools):
            for label in labels:
                folder = task.folder / label
                if (root / folder / "run.json").is_file():
                    task.read(root / folder, roster[label])
                else:
                    pending.append((folder / "run.json").as_posix())
    return pending


def feature_adversary_targets(root: Path, config: dict[str, Any]) -> list[str]:
    """Select only checks of existing verified scans, irrespective of primary host."""
    checker = reviewer(config, config["feature_adversary"])
    roster = _assignments(root, config)
    if not runs_here(config, checker) or not _matches(checker, roster):
        return []
    targets: list[str] = []
    for name in selected_sets(root, config.get("comparison_set")):
        for task in scan_tasks(root, name, tool_ids(root, config)):
            for label, primary in roster.items():
                folder = root / task.folder / label
                if primary.primary and (folder / "run.json").is_file():
                    tables = task.read(folder, primary)
                    check = feature_check(root, task, label, tables, roster[checker.label])
                    if not check.saved(root):
                        targets.append((check.folder / "run.json").as_posix())
    return targets


def default_review_targets(root: Path, config: dict[str, Any]) -> list[str]:
    """Return the report and session outputs required for the default primary reviews."""
    return [
        output
        for report in review_targets(root, config, default_only=True)
        for output in (report, Path(report).with_name("session.jsonl").as_posix())
    ]


def adversary_targets(root: Path, config: dict[str, Any]) -> list[str]:
    """Return every adversary report: each review checked by the next reviewer.

    Only adversaries this machine runs count, and a review another machine writes only once it
    is in the round: the sync brings it, and the next run checks it.
    """
    if not config.get("adversary") or len(reviewers(config)) < ADVERSARY_MIN_REVIEWERS:
        return []
    roster = _assignments(root, config)
    eligible = {str(run.path.parent) for run in load_comparison(root).runs}
    pending = {str(Path(t).parent) for t in review_targets(root, config)}
    local = {r.label for r in reviewers(config) if runs_here(config, r) and _matches(r, roster)}
    targets: list[str] = []
    for tool, run in tool_runs(root, config):
        for label, identity in roster.items():
            folder = f"reviews/{tool}/{run}/{label}"
            check = f"{folder}/adversary/{identity.adversary}"
            if (
                identity.adversary in local
                and (folder in eligible or folder in pending)
                and not has_evidence(root / check)
            ):
                targets.append(f"{check}/adversary.md")
    return targets


def run_args(config: dict[str, Any], label: str) -> str:
    """Return the `qpdac run` options selecting the harness and model of ``label``."""
    r = reviewer(config, label)
    args = f"--harness {r.harness} --model {r.model}"
    if config.get("timeout_min"):
        args += f" --timeout-min {config['timeout_min']}"
    if r.effort:
        args += f" --effort {r.effort}"
    if r.harness == "pi":
        args += f" --pi-agent-dir {Path(config['pi_agent_dir']).expanduser()}"
    return args


def codex_slots(config: dict[str, Any], label: str) -> int:
    """Return 1 for Codex runs, else 0; limits how many run at once (--resources codex=N)."""
    return 1 if reviewer(config, label).harness == "codex" else 0


def endpoint_slots(config: dict[str, Any], label: str, endpoint: str) -> int:
    """Return 1 when the review uses the named local endpoint."""
    return int(reviewer(config, label).local_endpoint == endpoint)


def selected_sets(root: Path, name: str | None) -> list[str]:
    """Resolve a selection in registry order before using any id as a folder name."""
    registry = load_registry(root)
    registry.select(name)
    return [s.id for s in registry.sets if name in ("all", s.id) or (name is None and s.is_default)]


@contextmanager
def set_workspace(root: Path, set_id: str) -> Generator[Path]:
    """Give each comparison independent persistent outputs and its own task templates.

    The transient working directory keeps the same paths for the runner and Snakemake.
    Only the selected set's evidence, logs and generated files are writable through it.
    """
    output = root / "output" / set_id
    templates = root / "prompts" / set_id
    if not templates.is_dir():
        msg = f"Missing prompt folder for {set_id}: {templates}"
        raise QpdaError(msg)
    build = root / "build"
    build.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=build) as tmp:
        work = Path(tmp)
        for name in ("config", "skills", "tools", "clones", "src", "workflow.smk"):
            (work / name).symlink_to(root / name)
        (work / ".venv").symlink_to(Path(sys.executable).parent.parent)
        (work / "prompts").symlink_to(templates)
        for name in ("reviews", "logs", ".snakemake"):
            (output / name).mkdir(exist_ok=True, parents=True)
            (work / name).symlink_to(output / name)
        (work / "build").symlink_to(output)
        yield work
