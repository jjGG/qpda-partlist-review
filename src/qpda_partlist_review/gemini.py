"""One independent Gemini primary review per selected tool and run.

Antigravity streams tool events rather than a transcript with the original user message.
Keep those private streams separate from the grid's publishable review evidence.
"""

from __future__ import annotations

import fcntl
import json
import re
import shutil
import subprocess
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory, mkdtemp
from typing import TYPE_CHECKING
from zipfile import ZIP_DEFLATED, ZipFile

from loguru import logger

from qpda_partlist_review.clones import clone_tool, copy_sources
from qpda_partlist_review.errors import QpdaError
from qpda_partlist_review.fields import integer, mapping, read_yaml, text
from qpda_partlist_review.prompts import pinned_prompt
from qpda_partlist_review.redact import default_replacements, redact_file
from qpda_partlist_review.reports import ReviewedComponent, check_complete, load_review
from qpda_partlist_review.runner import program_version, repository_state
from qpda_partlist_review.sets import load_registry

if TYPE_CHECKING:
    from collections.abc import Callable

    from qpda_partlist_review.clones import Clone
    from qpda_partlist_review.partlist import Partlist, Run
    from qpda_partlist_review.tools import ToolEntry

_SHARE = ("report.md", "prompt.md", "metadata.json")


@dataclass(frozen=True)
class GeminiConfig:
    """Effective Gemini settings for a new or resumed round."""

    model: str | None
    timeout_min: int


def _model_id(value: str, where: str) -> str:
    if not re.fullmatch(r"gemini-[a-z0-9.-]+", value):
        msg = f"{where}: choose a Gemini model ID from 'agy models'."
        raise QpdaError(msg)
    return value


def gemini_config(root: Path, folder: Path, requested: str | None) -> GeminiConfig:
    """Read the project defaults, keeping a saved model fixed on resume."""
    path = root / "config/gemini.yaml"
    data = mapping(read_yaml(path), str(path))
    if unknown := data.keys() - {"model", "timeout_min"}:
        msg = f"{path}: unknown settings {sorted(unknown)}"
        raise QpdaError(msg)
    minutes = integer(data, "timeout_min", str(path))
    if minutes <= 0:
        msg = f"{path}: timeout_min must be positive"
        raise QpdaError(msg)
    value = text(data, "model", str(path))
    model = None if value == "ask" else _model_id(value, f"{path}.model")
    if requested is not None:
        model = _model_id(requested, "--model")
    record = folder / "model.txt"
    if record.exists():
        saved = _model_id(record.read_text(encoding="utf-8").strip(), str(record))
        if requested is not None and requested != saved:
            msg = f"This round uses {saved}. Resume without --model or use a new output folder."
            raise QpdaError(msg)
        model = saved
    return GeminiConfig(model, minutes)


def _choose_model(ask: Callable[[], str]) -> str:
    subprocess.run(["agy", "models"], check=True)  # noqa: S607 (fixed CLI on PATH)
    return _model_id(ask().strip(), "Model")


def _execute(work: Path, log: Path, model: str, prompt: str, timeout_min: int) -> None:
    command = ["agy", "--model", model, "-p", prompt, "--output-format", "stream-json"]
    with log.open("xb") as stream:
        result = subprocess.run(  # noqa: S603 (prompt passed as a single argument, no shell)
            command,
            cwd=work,
            stdin=subprocess.DEVNULL,
            stdout=stream,
            timeout=timeout_min * 60,
            check=False,
        )
    if result.returncode:
        msg = f"Antigravity exited {result.returncode}. Check quota and permissions. See {log}"
        raise QpdaError(msg)
    observed: object = None
    status: object = None
    with log.open(encoding="utf-8") as events:
        for line in events:
            event = mapping(json.loads(line), str(log))
            if event.get("event") == "init":
                observed = mapping(event.get("init"), str(log)).get("model")
            elif event.get("event") == "result":
                status = mapping(event.get("result"), str(log)).get("status")
    if observed != model or status != "SUCCESS":
        msg = f"Antigravity did not confirm a successful run with {model}. See {log}"
        raise QpdaError(msg)


@dataclass(frozen=True)
class _Job:
    tool: str
    run: Run
    clones: tuple[Clone, ...]
    prompt: str
    dest: Path

    def validate(self, path: Path, book: Partlist) -> None:
        """Apply the grid's primary review checks to the exact component commits."""
        review = load_review(path, book)
        if (review.tool, review.run) != (self.tool, self.run.id):
            msg = f"Unexpected tool or run in {path}"
            raise QpdaError(msg)
        pins = tuple(
            ReviewedComponent(c.name, c.repository, c.version, c.commit) for c in self.clones
        )
        check_complete(review, self.run, pins, str(path))


@dataclass(frozen=True)
class _Round:
    root: Path
    folder: Path
    book: Partlist
    model: str
    timeout_min: int
    version: str | None
    revision: str | None
    dirty: bool | None

    def prepare(self, entry: ToolEntry, run: Run) -> _Job:
        """Resolve the selected components and render the ordinary QPDAC prompt."""
        clones = clone_tool(self.root, entry.tool, entry.components_for(run))
        prompt = pinned_prompt(self.root, "review", entry.tool, run, clones)
        return _Job(entry.tool, run, clones, prompt, self.folder / entry.tool / run.id)

    def review(self, job: _Job) -> bool:
        """Keep validated results, preserving failed attempts for diagnosis."""
        dest = job.dest
        dest.mkdir(parents=True, exist_ok=True)
        prompt = dest / "prompt.md"
        metadata = dest / "metadata.json"
        if metadata.is_file():
            meta = mapping(json.loads(metadata.read_text(encoding="utf-8")), str(metadata))
            if meta.get("model") != self.model or prompt.read_text(encoding="utf-8") != job.prompt:
                msg = f"Model or prompt changed at {dest}. Use a new --out folder."
                raise QpdaError(msg)
            job.validate(dest / "report.md", self.book)
            return True
        attempt = Path(mkdtemp(prefix="attempt-", dir=dest))
        (attempt / "prompt.md").write_text(job.prompt, encoding="utf-8")
        with TemporaryDirectory(prefix="qpdac-gemini-") as tmp:
            work = Path(tmp)
            copy_sources(self.root, job.tool, job.clones, work)
            started = datetime.now(UTC)
            start = time.monotonic()
            _execute(work, attempt / "session.jsonl", self.model, job.prompt, self.timeout_min)
            (self.folder / "model.txt").write_text(self.model + "\n", encoding="utf-8")
            report = work / "report.md"
            if report.is_symlink() or not report.is_file():
                msg = f"Antigravity wrote no regular report.md. Check permissions. See {attempt}"
                raise QpdaError(msg)
            saved = attempt / "report.md"
            shutil.copyfile(report, saved)
            redact_file(saved, default_replacements(work, repository=self.root))
            try:
                job.validate(saved, self.book)
            except QpdaError as exc:
                logger.warning("Incomplete review: {}", exc)
                return False
            info = {
                "tool": job.tool,
                "run": job.run.id,
                "model": self.model,
                "timeout_min": self.timeout_min,
                "harness": "Antigravity CLI",
                "version": self.version,
                "qpdac_commit": self.revision,
                "dirty": self.dirty,
                "started": started.isoformat(),
                "seconds": round(time.monotonic() - start, 1),
            }
            (attempt / "metadata.json").write_text(
                json.dumps(info, indent=2) + "\n", encoding="utf-8"
            )
            for name in _SHARE:
                (attempt / name).replace(dest / name)
            return True


def _archive(folder: Path, completed: list[Path]) -> Path:
    archive = folder.parent / f"{folder.name}.zip"
    with TemporaryDirectory(dir=folder.parent) as tmp:
        pending = Path(tmp) / "results.zip"
        with ZipFile(pending, "w", ZIP_DEFLATED) as bundle:
            for dest in completed:
                for name in _SHARE:
                    bundle.write(dest / name, (dest / name).relative_to(folder))
        pending.replace(archive)
    return archive


def gemini_round(
    root: Path, comparison: str, out: Path, model: str | None, ask: Callable[[], str]
) -> Path:
    """Run or resume a Gemini comparison and return the archive of validated reports."""
    registry = load_registry(root)
    jobs = registry.select(comparison)
    try:
        out.mkdir(mode=0o700, parents=True, exist_ok=True)
        with (out / ".lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            config = gemini_config(root, out, model)
            selected = config.model or _choose_model(ask)
            batch = _Round(
                root,
                out,
                registry.partlist,
                selected,
                config.timeout_min,
                program_version("agy"),
                *repository_state(root),
            )
            completed: list[Path] = []
            for i, (entry, run) in enumerate(jobs, 1):
                logger.info("[{}/{}] {} {} / {}", i, len(jobs), selected, entry.tool, run.id)
                job = batch.prepare(entry, run)
                if batch.review(job):
                    completed.append(job.dest)
            if len(completed) != len(jobs):
                msg = (
                    f"{len(completed)}/{len(jobs)} passed. Repeat the command for missing reviews."
                )
                raise QpdaError(msg)
            return _archive(out, completed)
    except subprocess.TimeoutExpired as exc:
        msg = (
            f"Antigravity timed out after {exc.timeout / 60:g} minutes. "
            "Repeat the command to resume."
        )
        raise QpdaError(msg) from exc
    except (OSError, subprocess.CalledProcessError, json.JSONDecodeError, EOFError) as exc:
        msg = f"Gemini round stopped. Check Antigravity CLI (agy) and the output folder: {exc}"
        raise QpdaError(msg) from exc
