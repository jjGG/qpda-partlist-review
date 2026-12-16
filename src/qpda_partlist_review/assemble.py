"""Assembly of the reviews into the comparison: which tools, runs and reviews it shows.

``qpdac export`` writes the result as data; the viewer draws it.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import TYPE_CHECKING

from qpda_partlist_review.check import SESSION_FILE, SHARED_FILE, check_prompt, verify_shared
from qpda_partlist_review.errors import QpdaError
from qpda_partlist_review.profile import ToolProfile, load_profile
from qpda_partlist_review.prompts import pinned_prompt
from qpda_partlist_review.reports import (
    ADVERSARY_FILE,
    REPORT_FILE,
    AdversaryReview,
    Review,
    ReviewedComponent,
    check_adversary_complete,
    check_complete,
    load_adversary,
    load_review,
)
from qpda_partlist_review.rounds import Round, load_round
from qpda_partlist_review.runinfo import RunInfo, load_run_info
from qpda_partlist_review.sets import ComparisonSet, load_registry
from qpda_partlist_review.tools import ARCHIVED_TOOLS_DIR, ToolEntry, tool_ids

if TYPE_CHECKING:
    from pathlib import Path

    from qpda_partlist_review.clones import Clone
    from qpda_partlist_review.partlist import Partlist, Run

IDENTIFIER = re.compile(
    r"(?<![\w.$:/\"'])[A-Za-z][A-Za-z0-9_]*(?:(?:\.|::|\$)[A-Za-z_][A-Za-z0-9_]*)*"
)
"""A name in a feature's implementation, such as ``impute.counts`` or ``DataSet.preprocess``."""

SHORT_LENGTH = 30
"""Length of a feature's short name when the implementation names no identifier."""

PROJECT_TITLE = "Quantitative Proteomics Downstream Analysis Comparison (QPDAC)"

SCORE_LEVELS = 5
"""Number of colour steps for a score; step ``n`` covers ``n/5`` up to ``(n+1)/5``."""


@dataclass(frozen=True)
class AdversaryRun:
    """An adversary review, with its folder name and path relative to the repository root."""

    label: str
    path: Path
    review: AdversaryReview


@dataclass(frozen=True)
class ReviewRun:
    """A review with its folder, adversaries and run record.

    The folder is given by name and by path relative to the repository root; the run record is
    the runner's ``run.json`` if the folder has one.
    """

    label: str
    path: Path
    review: Review
    adversaries: tuple[AdversaryRun, ...]
    info: RunInfo | None = None
    supplementary: bool = False

    def harness(self) -> str:
        """Return the harness with its version: from ``run.json``, else from the report."""
        return self.info.harness_label() if self.info else self.review.harness

    def model(self) -> str:
        """Return the model id: from ``run.json``, else from the report."""
        return self.info.model if self.info else self.review.model

    def short_model(self) -> str:
        """Return the model id without its provider, e.g. ``Qwen4-35B-A3B-FP8``."""
        return self.model().rsplit("/", 1)[-1]

    def name(self) -> str:
        """Return ``<harness>/<model>`` without the harness version, e.g. ``codex/gpt-6.2-sol``."""
        harness = self.info.harness if self.info else self.review.harness.split(" ", 1)[0]
        return f"{harness}/{self.model()}"

    def disputed(self) -> frozenset[str]:
        """Return the standards whose verdicts any adversary review disputed."""
        return frozenset(c for run in self.adversaries for c in run.review.disputed())

    def false_claims(self) -> frozenset[str]:
        """Return the feature labels any adversary review found to be false claims."""
        return frozenset(label for run in self.adversaries for label in run.review.false_claims())


@dataclass(frozen=True)
class Issue:
    """Preserved evidence omitted from the current scores."""

    tool: str
    run: str
    path: str
    reason: str


@dataclass(frozen=True)
class Comparison:
    """The active registry and the eligible evidence shared by its sets."""

    partlist: Partlist
    entries: tuple[ToolEntry, ...]
    profiles: dict[str, ToolProfile | None]
    runs: tuple[ReviewRun, ...]
    sets: tuple[ComparisonSet, ...]
    manifest: Round
    issues: tuple[Issue, ...]
    supplementary: tuple[ReviewRun, ...]


@dataclass
class Evidence:
    """Validate a single round without requiring local tool checkouts."""

    root: Path
    book: Partlist
    manifest: Round
    issues: list[Issue]

    def reject(self, folder: Path, error: QpdaError) -> None:
        """Expose the reason without local filesystem prefixes."""
        relative = folder.relative_to(self.root)
        self.issues.append(
            Issue(
                relative.parts[1],
                relative.parts[2],
                relative.as_posix(),
                str(error).replace(f"{self.root}/", ""),
            )
        )

    def identity(self, folder: Path, expected: str) -> RunInfo:
        """Match the runner's record to the intended reviewer."""
        info = load_run_info(folder)
        intended = self.manifest.reviewers.get(expected)
        if (
            not info
            or not intended
            or folder.name != expected
            or (info.harness, info.model, info.effort)
            != (intended.harness, intended.model, intended.effort)
        ):
            msg = f"Missing or mismatched reviewer record for {expected}"
            raise QpdaError(msg)
        return info

    def pins(self, entry: ToolEntry, run: Run) -> tuple[Clone, ...]:
        """Require matching selection, repositories and requested versions."""
        key = f"{entry.tool}/{run.id}"
        pins = self.manifest.pins.get(key, ())
        if [(c.name, c.repository, c.version) for c in entry.components_for(run)] != [
            (p.name, p.repository, p.version) for p in pins
        ]:
            msg = f"Missing or changed round pins for {key}"
            raise QpdaError(msg)
        return pins

    def primary(self, folder: Path, entry: ToolEntry, run: Run) -> ReviewRun:
        """Collect a matching report and independently check its adversary evidence."""
        path = folder / REPORT_FILE
        report = load_review(path, self.book)
        _check_place(path, self.root, report.tool, report.run)
        pins = self.pins(entry, run)
        info = self.identity(folder, folder.name)
        reviewer = self.manifest.reviewers[folder.name]
        if not reviewer.primary:
            msg = "Reviewer outside the primary roster"
            raise QpdaError(msg)
        check_complete(
            report,
            run,
            tuple(ReviewedComponent(c.name, c.repository, c.version, c.commit) for c in pins),
            str(path),
            legacy_features=not info.standards_only,
        )
        expected = pinned_prompt(
            self.root,
            "review",
            entry.tool,
            run,
            pins,
            skill_commit=info.skill_commit,
            legacy_features=not info.standards_only,
        )
        supplementary = False
        if (folder / SHARED_FILE).is_file() and not (folder / SESSION_FILE).exists():
            supplementary = verify_shared(folder, expected, info.prompt_check)
        else:
            _verify_message(folder, expected)
        checks: list[AdversaryRun] = []
        for sub in sorted(folder.glob("adversary/*")):
            if not has_evidence(sub):
                continue
            try:
                checker = self.identity(sub, reviewer.adversary or "")
                checked = load_adversary(sub / ADVERSARY_FILE, self.book)
                _check_place(sub / ADVERSARY_FILE, self.root, checked.tool, checked.run)
                check_adversary_complete(checked, report, True, str(sub))
                _verify_message(
                    sub,
                    pinned_prompt(
                        self.root,
                        "adversary",
                        entry.tool,
                        run,
                        pins,
                        folder,
                        skill_commit=checker.skill_commit,
                        legacy_features=not checker.standards_only,
                    ),
                )
            except QpdaError as error:
                self.reject(sub, error)
            else:
                checks.append(
                    AdversaryRun(sub.name, (sub / ADVERSARY_FILE).relative_to(self.root), checked)
                )
        return ReviewRun(
            folder.name, path.relative_to(self.root), report, tuple(checks), info, supplementary
        )


def _verify_message(folder: Path, expected: str) -> None:
    result = check_prompt(folder)
    if not result.passed or result.expected != expected.strip():
        msg = "Saved prompt or first message differs from the expected prompt"
        raise QpdaError(msg)


def has_evidence(folder: Path) -> bool:
    """Empty job directories left by interrupted jobs have no evidence to preserve."""
    return folder.is_dir() and any(folder.iterdir())


def load_comparison(root: Path) -> Comparison:
    """Assemble eligible evidence once for all sets, preserving reasons for rejected reports."""
    active = set(tool_ids(root))
    for path in (root / "reviews").glob(f"*/*/*/{REPORT_FILE}"):
        tool = path.relative_to(root).parts[1]
        if tool not in active and not (root / ARCHIVED_TOOLS_DIR / f"{tool}.yaml").is_file():
            msg = f"reviews of {tool} have no tool entry in tools/"
            raise QpdaError(msg)
    registry = load_registry(root)
    profiles = {e.tool: load_profile(root, e.tool) for e in registry.entries}
    evidence = Evidence(root, registry.partlist, load_round(root), [])
    runs: list[ReviewRun] = []
    extra: list[ReviewRun] = []
    pairs = {pair for group in registry.sets for pair in group.pairs()}
    for run in registry.partlist.runs:
        for entry in registry.entries:
            parent = root / "reviews" / entry.tool / run.id
            selected = (entry.tool, run.id) in pairs
            for folder in sorted(parent.glob("*")):
                if not has_evidence(folder) or not (selected or (folder / SHARED_FILE).is_file()):
                    continue
                try:
                    result = evidence.primary(folder, entry, run)
                except QpdaError as error:
                    evidence.reject(folder, error)
                else:
                    (extra if result.supplementary or not selected else runs).append(result)
    return Comparison(
        registry.partlist,
        registry.entries,
        profiles,
        tuple(runs),
        registry.sets,
        evidence.manifest,
        tuple(evidence.issues),
        tuple(extra),
    )


def short_name(implementation: str) -> str:
    """Return the first function- or option-like name in a feature's implementation.

    A name is function-like when a parenthesis follows (``impute_from_model()`` when the
    parentheses are empty, else ``impute.counts``), and option-like when it contains ".",
    "_", "::" or "$" (``DataSet.preprocess``) or an argument "=" follows. Names inside a
    version or file name such as ``pkg_1.2.3.tar.gz`` are skipped.

    Returns:
        The name, or the first 30 characters of the implementation, with "…" when cut.
    """
    for match in IDENTIFIER.finditer(implementation):
        name, rest = match.group(0), implementation[match.end() :]
        if rest.startswith("()"):
            return f"{name}()"
        if re.match(r"\.\d|\w", rest):
            continue
        if rest.startswith("(") or re.search(r"[._$]|::", name) or re.match(r"\s*=(?!=)", rest):
            return name
    flat = " ".join(implementation.split())
    return flat if len(flat) <= SHORT_LENGTH else flat[:SHORT_LENGTH].rstrip() + "…"


def _check_place(path: Path, root: Path, tool: str, run: str) -> None:
    folder_tool, folder_run = path.relative_to(root).parts[1:3]
    if (tool, run) != (folder_tool, folder_run):
        msg = f"{path}: reports on {tool}/{run} but is filed under {folder_tool}/{folder_run}"
        raise QpdaError(msg)


def adversary_findings(run: AdversaryRun, target: Review) -> list[str]:
    """Summarize an adversary review of ``target``: disputes, false claims, unchecked items.

    Returns:
        Findings such as "1 of 4 verdicts disputed" and "2 unchecked features".
    """
    review = run.review
    verdicts = {verdict.standard for verdict in target.verdicts}
    checked = verdicts.intersection(check.standard for check in review.verdict_checks)
    findings = [f"{len(review.disputed() & checked)} of {len(checked)} verdicts disputed"]
    features = target.feature_labels_to_check()
    false = len(review.false_claims() & features)
    if false:
        findings.append(f"{false} false feature claim{'s' if false > 1 else ''}")
    if review.prompt_check == "failed":
        findings.append("prompt check failed")
    unchecked_verdicts = len(verdicts - checked)
    if unchecked_verdicts:
        findings.append(
            f"{unchecked_verdicts} unchecked verdict{'s' if unchecked_verdicts != 1 else ''}"
        )
    unchecked_features = len(
        features.difference(
            check.label for check in review.feature_checks if check.outcome != "not checked"
        )
    )
    if unchecked_features:
        findings.append(
            f"{unchecked_features} unchecked feature{'s' if unchecked_features != 1 else ''}"
        )
    return findings
