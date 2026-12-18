"""Independent checks of immutable feature scans, separate from the standards rotation."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from qpda_partlist_review.check import FEATURES_FILE, PROMPT_FILE, SESSION_FILE, check_prompt
from qpda_partlist_review.citations import citation_error
from qpda_partlist_review.errors import QpdaError
from qpda_partlist_review.features import scan_tasks
from qpda_partlist_review.fields import mapping, one_of, optional_text, read_yaml, text
from qpda_partlist_review.prompts import components_block
from qpda_partlist_review.reports import ADVERSARY_FILE
from qpda_partlist_review.rounds import Identity, load_round
from qpda_partlist_review.runinfo import RUN_INFO_FILE, load_run_info
from qpda_partlist_review.structural import SKILL, inspect_claims

if TYPE_CHECKING:
    from qpda_partlist_review.clones import Clone
    from qpda_partlist_review.features import Row, Scan, Tables
    from qpda_partlist_review.rounds import Round
    from qpda_partlist_review.sets import ComparisonSet

STRUCTURAL = "structural.json"
EXTENSION = SKILL / "review.mjs"
_FIELDS = ("claim", "verdict", "reason", "correction", "evidence")
_VERDICTS = ("confirmed", "contradicted", "insufficient evidence")


@dataclass(frozen=True)
class Findings:
    """Public, unscored evidence for exactly one saved primary report."""

    label: str
    report: str
    structural: str
    verdicts: dict[str, Row]


def configured_checker(root: Path) -> str | None:
    """The feature checker is independent of the chapter assignments."""
    path = root / "config/review-grid.yaml"
    return optional_text(mapping(read_yaml(path), str(path)), "feature_adversary", str(path))


def _row(line: str, where: str) -> Row:
    try:
        raw = mapping(json.loads(line), where)
    except json.JSONDecodeError as error:
        msg = f"{where}: expected a JSON object per line"
        raise QpdaError(msg) from error
    row = {key: text(raw, key, where).strip() for key in _FIELDS}
    verdict = one_of(row["verdict"], _VERDICTS, where)
    if set(raw) != set(_FIELDS) or not row["reason"] or not row["evidence"]:
        msg = f"{where}: use exactly {_FIELDS} with a reason and pinned evidence"
        raise QpdaError(msg)
    if verdict == "contradicted" and not row["correction"]:
        msg = f"{where}: provide a correction for the contradicted claim"
        raise QpdaError(msg)
    return row


def validate_check(
    path: Path, pins: tuple[Clone, ...], claims: dict[str, Row], source: Path | None = None
) -> dict[str, Row]:
    """Require exactly one justified verdict per original row, including negative claims."""
    results: dict[str, Row] = {}
    errors: list[str] = []
    for i, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        row = _row(line, f"{path.name} line {i}")
        key = row.pop("claim")
        if key in results or key not in claims:
            msg = f"Duplicate or unknown claim {key}"
            raise QpdaError(msg)
        for url in row["evidence"].split():
            if problem := citation_error(pins, url, source):
                errors.append(f"{key}: {problem}: {url}")
        results[key] = row
    if missing := claims.keys() - results.keys():
        errors.append(f"Missing verdicts for {sorted(missing)}")
    if errors:
        raise QpdaError("\n".join(errors))
    return results


def _hash(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


@dataclass(frozen=True)
class FeatureCheck:
    """One session per verified scan. Paths are relative to the set workspace."""

    folder: Path
    checker: Identity
    claims: dict[str, Row]
    pins: tuple[Clone, ...]
    task: str

    def prompt(self, structural: str) -> str:
        """Bind the session to the advisory evidence without needing R to read an archive."""
        return (
            f"{self.task}\nStructural SHA-256 {hashlib.sha256(structural.encode()).hexdigest()}\n"
        )

    def structure(self, root: Path, source: Path) -> str:
        """Produce the same evidence for a preview or an actual session."""
        return json.dumps(
            inspect_claims(root, source, self.pins, self.claims), sort_keys=True, indent=2
        )

    def saved(self, root: Path) -> list[Findings]:
        """Partial, stale or invalid checks do not hide a primary or enter the comparison."""
        folder = root / self.folder
        try:
            info = load_run_info(folder)
            if not info or (info.harness, info.model, info.effort, info.prompt_check) != (
                self.checker.harness,
                self.checker.model,
                self.checker.effort,
                "passed",
            ):
                return []
            structural = (folder / STRUCTURAL).read_text(encoding="utf-8")
            result = check_prompt(folder)
            if not result.passed or result.expected != self.prompt(structural).strip():
                return []
            verdicts = validate_check(folder / ADVERSARY_FILE, self.pins, self.claims)
        except (OSError, ValueError, QpdaError):
            return []
        return [
            Findings(
                self.checker.label,
                (self.folder / ADVERSARY_FILE).as_posix(),
                (self.folder / STRUCTURAL).as_posix(),
                verdicts,
            )
        ]


def feature_check(
    root: Path, scan: Scan, label: str, tables: Tables, checker: Identity
) -> FeatureCheck:
    """Bind stable row keys to the exact scan, checker, rules and parsing code."""
    primary = scan.folder / label
    files = [primary / name for name in (FEATURES_FILE, SESSION_FILE, PROMPT_FILE, RUN_INFO_FILE)]
    files.extend([SKILL / "functions.R", EXTENSION])
    inputs = [_hash(root / path) for path in files]
    inputs.append(_hash(Path(__file__).with_name("structural.py")))
    claims = {
        f"{table}:{i}": row for table, rows in tables.items() for i, row in enumerate(rows, 1)
    }
    templates = root / "prompts"
    if (templates / scan.set_id).is_dir():
        templates /= scan.set_id
    template = (templates / "feature_adversary.md").read_text(encoding="utf-8")
    intro = template.format(
        tool=scan.entry.tool,
        set_id=scan.set_id,
        label=label,
        checker=checker.label,
        count=len(claims),
        components=components_block(scan.pins),
    )
    rules = (root / SKILL / "SKILL.md").read_text(encoding="utf-8")
    task = f"{intro}\n{rules}\nInput SHA-256 {hashlib.sha256(''.join(inputs).encode()).hexdigest()}"
    revision = hashlib.sha256(task.encode()).hexdigest()[:20]
    return FeatureCheck(
        primary / "adversary" / checker.label / revision, checker, claims, scan.pins, task
    )


def resolve_check(root: Path, scan: Scan, report: Path, checker_label: str | None) -> FeatureCheck:
    """Reject foreign paths, wrong reviewers and stale scans before starting a model."""
    roster = load_round(root).reviewers
    label = report.parent.name
    primary = roster.get(label)
    checker = roster.get(checker_label or "")
    if not checker or checker.harness != "pi" or checker.label != configured_checker(root):
        msg = "Use the configured pi feature adversary from this round"
        raise QpdaError(msg)
    folder = root / scan.folder / label
    if not primary or not primary.primary or report.resolve() != (folder / FEATURES_FILE).resolve():
        msg = f"Expected the current {FEATURES_FILE} for {scan.entry.tool} in {scan.set_id}"
        raise QpdaError(msg)
    return feature_check(root, scan, label, scan.read(folder, primary), checker)


@dataclass(frozen=True)
class ScanResult:
    """A complete scan for this revision, kept separate from scored review runs."""

    set_id: str
    tool: str
    label: str
    report: str
    tables: Tables
    adversaries: list[Findings]


def completed_scans(
    root: Path, groups: tuple[ComparisonSet, ...], manifest: Round
) -> list[ScanResult]:
    """Use only current, verified scans. Ignore partial writes and older input revisions."""
    results: list[ScanResult] = []
    checker = manifest.reviewers.get(configured_checker(root) or "")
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
                            feature_check(root, task, label, tables, checker).saved(root)
                            if checker
                            else [],
                        )
                    )
    return results
