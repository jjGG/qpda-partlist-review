"""A review round as one zip for Zenodo: the reviews of the compared tools, with the export.

The zip holds every file under ``reviews/<tool>/`` for the tools in ``tools/`` (reports,
adversary reviews, prompts, run records and the agent sessions, which git does not keep), the
export ``qpdac.json`` and a README. It is checked before it is written: each run needs its
session, and no file may name a host of the local model servers.
"""

from __future__ import annotations

import json
import re
import zipfile
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TYPE_CHECKING

from qpda_partlist_review.assemble import Evidence
from qpda_partlist_review.check import PROMPT_FILE, SESSION_FILE
from qpda_partlist_review.errors import QpdaError
from qpda_partlist_review.export import EXPORT_FILE, Json, export_data
from qpda_partlist_review.fields import as_mapping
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
    """Write the round's zip, ``qpdac-reviews-<date>.zip``, into ``folder``.

    Args:
        root: Repository root.
        folder: Folder for the zip, created if missing.
        now: Time to record as the export time; defaults to the current time. Its date names
            the zip.

    Returns:
        The zip.

    Raises:
        QpdaError: If a run lacks its session, a file names a local model host, or the export
            fails; nothing is written then.
    """
    data = export_data(root, now)
    tools = tool_ids(root)
    files = [
        path
        for tool in tools
        for path in sorted((root / REVIEWS_DIR / tool).rglob("*"))
        if path.is_file()
    ]
    files.extend(
        root / "config" / name for name in ("sets.tsv", "set_tools.tsv", "set_chapters.tsv")
    )
    if (root / ROUND).is_file():
        files.append(root / ROUND)
    runs = [path.parent for path in files if path.name in (REPORT_FILE, ADVERSARY_FILE)]
    missing = [run for run in runs if not (run / SESSION_FILE).is_file()]
    if missing:
        names = [str(run.relative_to(root)) for run in missing]
        msg = f"runs without {SESSION_FILE}: {_shown(names)}"
        raise QpdaError(msg)
    hosts = _model_hosts()
    leaks = [
        f"{path.relative_to(root)} ({match})"
        for path in files
        if (match := _host_in(path.read_text(encoding="utf-8", errors="replace"), hosts))
    ]
    if leaks:
        msg = f"files naming a local model host: {_shown(leaks)}"
        raise QpdaError(msg)
    build = as_mapping(data.get("build")) or {}
    date = str(build.get("generated"))[:10]
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"qpdac-reviews-{date}.zip"
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        for file in files:
            archive.write(file, file.relative_to(root).as_posix())
        archive.writestr(EXPORT_FILE, json.dumps(data, ensure_ascii=False, indent=1) + "\n")
        archive.writestr("README.md", _readme(data, date, tools, len(runs)))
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

QPDAC, the Quantitative Proteomics Downstream Analysis Comparison, compares downstream analysis tools for quantitative proteomics against chapters of standards, rOpenSci's and QPDA's own. AI agents review each run, a set of sections of one chapter, of each tool at a pinned version: every standard of its sections judged Y, N or NA, and the feature rows of its sections; a second model checks each review.

- Round: {date}
- Repository: {data.get("repository")}, commit {commit}{dirty}
- Tools: {", ".join(tools)}
- Runs: {runs}, reviews and adversary reviews

## Layout

- `{EXPORT_FILE}` contains eligible reports, set-specific scores and coverage. Its `issues` list explains why preserved records were omitted.
- `config/sets.tsv`, `config/set_tools.tsv` and `config/set_chapters.tsv` define the comparison sets.
- `reviews/round.json` records the intended reviewers, adversary assignments and resolved commits for rounds with a manifest.
- `reviews/<tool>/<run>/<harness>-<model>/`: one review
    - `report.md`: the review
    - `prompt.md`: the full prompt the run started from, for runs since commit fe2bbe7; earlier reports quote their prompt in their Prompt section
    - `session.jsonl`: the agent session, with local paths and hosts redacted
    - `run.json`: model, harness version, duration, tokens, prompt check and the repository commit
    - `adversary/<harness>-<model>/`: the second review of this run, with `adversary.md` and the same files

## Licence

The reports, prompts, run records and `{EXPORT_FILE}` are released under CC-BY 4.0. Source code quoted in reports and sessions keeps the licence of the tool it comes from.
"""  # noqa: E501 (page text, one paragraph per line)
