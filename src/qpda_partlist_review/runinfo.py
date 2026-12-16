"""Run metadata: ``run.json``, written by the runner next to the copied report and session.

It records what the runner knows about a run, so that the harness, its version and the cost do
not depend on what the model writes into the report.
"""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass
from typing import TYPE_CHECKING

from qpda_partlist_review.errors import QpdaError
from qpda_partlist_review.fields import field, flag, mapping, one_of, optional_text, text
from qpda_partlist_review.reports import PROMPT_CHECKS

if TYPE_CHECKING:
    from pathlib import Path


def model_slug(model: str) -> str:
    """Return the model's portion of the run-folder label."""
    return re.sub(r"[/:.]", "-", model.lower())


RUN_INFO_FILE = "run.json"
"""File name of the run metadata, next to the copied report."""


@dataclass(frozen=True)
class RunInfo:
    """The content of ``run.json``.

    Attributes:
        harness: "claude-code", "pi", "codex" or "gemini".
        harness_version: Version printed by ``<harness> --version``; None if unknown.
        model: Model id as given to the harness.
        started: Start of the run, ISO 8601 in UTC, e.g. ``2026-12-08T18:13:07Z``.
        duration_s: Wall-clock duration of the harness run, in seconds.
        cost_usd: Claude Code only: ``total_cost_usd`` of the run; None otherwise.
        tokens: Token usage reported by the harness (Claude Code and Gemini: the result's ``usage``;
            Codex: the last turn's ``usage``); None for pi or when not reported.
        prompt_check: "passed" or "failed": the prompt check of the copied run.
        skill_commit: Commit of this repository (skills, prompts, chapters) the run used;
            None if unknown.
        skill_dirty: Whether the repository had uncommitted changes then; None if unknown.
        effort: Effort level the harness was given; None for its default.
        standards_only: Use the separate standards template when replaying a review.
    """

    harness: str
    harness_version: str | None
    model: str
    started: str
    duration_s: float
    cost_usd: float | None
    tokens: dict[str, object] | None
    prompt_check: str
    skill_commit: str | None = None
    skill_dirty: bool | None = None
    effort: str | None = None
    standards_only: bool = False

    def model_label(self) -> str:
        """Return the model with its effort level, e.g. ``claude-opus-5-5, effort medium``."""
        return f"{self.model}, effort {self.effort}" if self.effort else self.model

    def harness_label(self) -> str:
        """Return the harness with its version, e.g. ``codex 0.174.0``, or the bare name."""
        if self.harness_version is None:
            return self.harness
        return f"{self.harness} {self.harness_version}"


def write_run_info(path: Path, info: RunInfo) -> None:
    """Write ``info`` as JSON to ``path``."""
    path.write_text(json.dumps(asdict(info), indent=2, ensure_ascii=False) + "\n", "utf-8")


def load_run_info(run_dir: Path) -> RunInfo | None:
    """Read the ``run.json`` of a run folder.

    Args:
        run_dir: Folder with the report, the session and possibly ``run.json``.

    Returns:
        The run metadata, or None if the folder has no ``run.json``.

    Raises:
        QpdaError: If ``run.json`` is not valid JSON or a value has the wrong type.
    """
    path = run_dir / RUN_INFO_FILE
    if not path.is_file():
        return None
    where = str(path)
    try:
        value: object = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        msg = f"{where}: invalid JSON: {error}"
        raise QpdaError(msg) from error
    data = mapping(value, where)
    tokens = data.get("tokens")
    return RunInfo(
        harness=text(data, "harness", where),
        harness_version=optional_text(data, "harness_version", where),
        model=text(data, "model", where),
        started=text(data, "started", where),
        duration_s=_number(data, "duration_s", where),
        cost_usd=None if data.get("cost_usd") is None else _number(data, "cost_usd", where),
        tokens=None if tokens is None else mapping(tokens, f"{where}.tokens"),
        prompt_check=one_of(
            text(data, "prompt_check", where), PROMPT_CHECKS, f"{where}.prompt_check"
        ),
        skill_commit=optional_text(data, "skill_commit", where),
        skill_dirty=None if data.get("skill_dirty") is None else flag(data, "skill_dirty", where),
        effort=optional_text(data, "effort", where),
        standards_only="standards_only" in data and flag(data, "standards_only", where),
    )


def _number(data: dict[str, object], key: str, where: str) -> float:
    value = field(data, key, where)
    if isinstance(value, bool) or not isinstance(value, int | float):
        msg = f"{where}.{key}: expected a number, got {value!r}"
        raise QpdaError(msg)
    return float(value)
