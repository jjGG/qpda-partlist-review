"""Version published comparison data and its evidence independently of the viewer."""

from __future__ import annotations

import hashlib
import json
import re
import zipfile
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TYPE_CHECKING

from qpda_partlist_review.assemble import Evidence
from qpda_partlist_review.check import PROMPT_FILE, SESSION_FILE, SHARED_FILE
from qpda_partlist_review.errors import QpdaError
from qpda_partlist_review.export import EXPORT_FILE, Json, export_data
from qpda_partlist_review.fields import as_mapping, mapping, mappings, text
from qpda_partlist_review.redact import pi_endpoint_replacements
from qpda_partlist_review.reports import ADVERSARY_FILE, REPORT_FILE
from qpda_partlist_review.rounds import ROUND, load_round
from qpda_partlist_review.runinfo import RUN_INFO_FILE
from qpda_partlist_review.runner import REVIEWS_DIR, pi_agent_dir_default
from qpda_partlist_review.sets import load_registry
from qpda_partlist_review.tools import tool_ids

if TYPE_CHECKING:
    from datetime import datetime

SNAPSHOT_DIR = Path("build/snapshots")
"""Default folder of the zips, relative to the repository root; git ignores ``build/``."""

INTERNAL_HOST = re.compile(r"fgcz-c-\d+[\w.-]*")
"""FGCZ compute nodes, which serve the local models; no published file may name one."""

SHOWN = 10
"""Most offending files an error lists."""


def write_review_zip(root: Path, comparison: str, label: str, folder: Path) -> Path:
    """Share only validated reports, prompts and run records for one reviewer and set."""
    registry = load_registry(root)
    evidence = Evidence(root, registry.partlist, load_round(root), [])
    archive = folder.parent / f"{folder.name}.zip"
    with TemporaryDirectory(dir=folder.parent) as tmp:
        pending = Path(tmp) / "results.zip"
        with zipfile.ZipFile(pending, "w", zipfile.ZIP_DEFLATED) as bundle:
            for entry, run in registry.select(comparison):
                dest = root / REVIEWS_DIR / entry.tool / run.id / label
                evidence.primary(dest, entry, run)
                for name in (REPORT_FILE, PROMPT_FILE, RUN_INFO_FILE):
                    bundle.write(dest / name, (dest / name).relative_to(root / REVIEWS_DIR))
        pending.replace(archive)
    return archive


def write_snapshot(root: Path, folder: Path, now: datetime | None = None) -> Path:
    """Archive the current evidence once, preserving earlier versions in the same folder."""
    runs = (
        path.parent
        for tool in tool_ids(root)
        for path in (root / REVIEWS_DIR / tool).rglob("*.md")
        if path.name in (REPORT_FILE, ADVERSARY_FILE)
        and path.relative_to(root / REVIEWS_DIR).parts[1] != "features"
    )
    missing = [
        str(run.relative_to(root))
        for run in runs
        if not (run / SESSION_FILE).is_file() and not (run / SHARED_FILE).is_file()
    ]
    if missing:
        msg = f"runs without {SESSION_FILE}: {_shown(missing)}"
        raise QpdaError(msg)
    return archive_export(root, folder, export_data(root, now))


def _evidence_paths(root: Path, data: Json) -> set[Path]:
    """Select only the public primary and adversary reports and their accompanying files."""
    reports = [
        Path(text(row, "report", where))
        for row, where in mappings(data, "supplementary", EXPORT_FILE, optional=True)
    ]
    paths: set[Path] = set()
    for scan, where in mappings(data, "feature_scans", EXPORT_FILE, optional=True):
        reports.append(Path(text(scan, "report", where)))
        for check, location in mappings(scan, "adversaries", where, optional=True):
            path = Path(text(check, "report", location))
            reports.append(path)
            paths.add(path.with_name("structural.json"))
    for row, where in mappings(data, "reviews", EXPORT_FILE):
        reports.append(Path(text(row, "report", where)))
        for check, location in mappings(row, "adversaries", where):
            reports.append(Path(text(check, "report", location)))
    for path in reports:
        folder = root / path.parent
        shared = (folder / SHARED_FILE).is_file() and not (folder / SESSION_FILE).exists()
        evidence = SHARED_FILE if shared else SESSION_FILE
        paths.update(
            path.parent / name for name in (path.name, PROMPT_FILE, RUN_INFO_FILE, evidence)
        )
    return paths


def _version(root: Path, files: list[Path], data: Json) -> str:
    """Identify the exported data and evidence independently of the viewer build."""
    results = {key: value for key, value in data.items() if key != "build"}
    digest = hashlib.sha256(json.dumps(results, sort_keys=True).encode())
    for path in files:
        digest.update(path.relative_to(root).as_posix().encode())
        with path.open("rb") as stream:
            digest.update(hashlib.file_digest(stream, "sha256").digest())
    return digest.hexdigest()[:16]


def _checked_files(root: Path, data: Json) -> list[Path]:
    """Reject missing evidence and local host names before archiving public files."""
    allowed = _evidence_paths(root, data)
    files = [
        path
        for tool in tool_ids(root)
        for path in (root / REVIEWS_DIR / tool).rglob("*")
        if path.is_file() and path.relative_to(root) in allowed
    ]
    missing = sorted(allowed - {path.relative_to(root) for path in files})
    if missing:
        msg = f"missing review evidence: {_shown([str(path) for path in missing])}"
        raise QpdaError(msg)
    files.extend(
        root / "config" / name for name in ("sets.tsv", "set_tools.tsv", "set_chapters.tsv")
    )
    if (root / ROUND).is_file():
        files.append(root / ROUND)
    hosts = _model_hosts()
    leaks = [
        f"{path.relative_to(root)} ({match})"
        for path in files
        if (match := _host_in(path.read_text(encoding="utf-8", errors="replace"), hosts))
    ]
    if leaks:
        msg = f"files naming a local model host: {_shown(leaks)}"
        raise QpdaError(msg)
    return sorted(files)


def archive_export(root: Path, folder: Path, data: Json) -> Path:
    """Return an immutable ZIP of the given export and its eligible evidence.

    A rebuild of unchanged data reuses the original timestamp and archive bytes.
    """
    selected = _checked_files(root, data)
    version = _version(root, selected, data)
    existing = next(folder.glob(f"qpdac-reviews-*-{version}.zip"), None)
    if existing:
        return existing
    generated = text(mapping(data["build"], "build"), "generated", "build")
    reports = [p for p in selected if p.name in (REPORT_FILE, ADVERSARY_FILE, "features.md")]
    tools = sorted({path.relative_to(root).parts[1] for path in reports})
    stamp = generated.replace("-", "").replace(":", "")
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"qpdac-reviews-{stamp}-{version}.zip"
    with TemporaryDirectory(dir=folder) as tmp:
        pending = Path(tmp) / path.name
        with zipfile.ZipFile(pending, "w", zipfile.ZIP_DEFLATED) as archive:
            for file in selected:
                archive.write(file, file.relative_to(root).as_posix())
            archive.writestr(EXPORT_FILE, json.dumps(data, ensure_ascii=False, indent=1) + "\n")
            archive.writestr("README.md", _readme(data, generated, tools, len(reports)))
        path.hardlink_to(pending)
    return path


def _model_hosts() -> list[str]:
    """Return the hosts of the configured pi providers, the local model servers."""
    replacements = pi_endpoint_replacements(pi_agent_dir_default())
    return [text for text, mark in replacements.items() if mark == "<pi-provider-host>"]


def _host_in(text: str, hosts: list[str]) -> str | None:
    if match := INTERNAL_HOST.search(text):
        return match.group(0)
    return next((host for host in hosts if host in text), None)


def _shown(items: list[str]) -> str:
    more = f" and {len(items) - SHOWN} more" if len(items) > SHOWN else ""
    return ", ".join(items[:SHOWN]) + more


def _readme(data: Json, date: str, tools: list[str], runs: int) -> str:
    build = as_mapping(data.get("build")) or {}
    commit = build.get("commit") or "unknown"
    dirty = " (with uncommitted changes)" if build.get("dirty") else ""
    return f"""# QPDAC review round {date}

This archive contains the comparison and the evidence behind it. Each review assesses a pinned version of one tool against a set of standards. Where available, an adversary review records a second model's assessment.

- Round: {date}
- Repository: {data.get("repository")}, commit {commit}{dirty}
- Tools: {", ".join(tools)}
- Runs: {runs}, including standards reviews, adversary reviews and feature scans

## Layout

- `{EXPORT_FILE}` contains eligible reports, set-specific scores and coverage. Its `issues` list explains any omissions.
- `config/sets.tsv`, `config/set_tools.tsv` and `config/set_chapters.tsv` define the comparison sets.
- `reviews/round.json` records the intended reviewers, adversary assignments and resolved commits for rounds with a manifest.
- `reviews/<tool>/features/<set>/<revision>/<reviewer>/`: an independent scan with `features.md`, its complete prompt, run record and session
- `reviews/<tool>/<run>/<harness>-<model>/`: one review
    - `report.md`: the review
    - `prompt.md`: the full prompt the run started from, for runs since commit fe2bbe7; earlier reports quote their prompt in their Prompt section
    - `session.jsonl` contains the redacted session when shared. For contributed reviews without a session, `shared.json` records file checksums and whether the report is supplementary. Supplementary reports are excluded from scores.
    - `run.json`: model, harness version, duration, tokens, prompt check and the repository commit
    - `adversary/<harness>-<model>/`: the second review of this run, with `adversary.md` and the same files

## Licence

The reports, prompts, run records and `{EXPORT_FILE}` are released under CC-BY 4.0. Source code quoted in reports and sessions keeps the licence of the tool it comes from.
"""  # noqa: E501 (page text, one paragraph per line)
