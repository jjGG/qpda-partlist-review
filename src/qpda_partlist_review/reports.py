"""Review and adversary reports: the ``qpda:`` block of a Markdown front matter.

The formats are fixed by ``skills/qpda-review/references/report-template.md`` and
``skills/qpda-adversary-review/references/adversary-template.md``.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import TYPE_CHECKING

from qpda_partlist_review.errors import QpdaError
from qpda_partlist_review.fields import (
    field,
    integer,
    mapping,
    mappings,
    one_of,
    optional_text,
    parse_yaml,
    text,
    texts,
    unique,
)

if TYPE_CHECKING:
    from pathlib import Path

    from qpda_partlist_review.partlist import Partlist, Run

REPORT_SCHEMA = 2
"""Schema of the ``qpda:`` block: a report reviews one run."""

REPORT_FILE = "report.md"
"""File name of a review report."""

ADVERSARY_FILE = "adversary.md"
"""File name of an adversary review."""

VERDICTS = ("Y", "N", "NA")
"""Allowed verdict values of a review, as in rOpenSci's srr compliance assessment: met, not met,
not applicable."""

VERDICT_OUTCOMES = ("confirmed", "disputed")
"""Allowed outcomes of an adversary verdict check."""

SHA = re.compile(r"[0-9a-f]{40}")
"""A full git commit SHA."""

FEATURE_STATUSES = ("found", "not found", "unclear")
"""Allowed statuses of a feature row in a review."""

FEATURE_OUTCOMES = ("confirmed", "false claim", "duplicate", "not checked")
"""Allowed outcomes of an adversary feature check; "duplicate" only for a proposed new row."""

PROMPT_CHECKS = ("passed", "failed")
"""Allowed values of an adversary review's prompt check."""


@dataclass(frozen=True)
class ReviewedComponent:
    """A component's repository, pinned version and resolved commit."""

    name: str
    repository: str
    version: str
    commit: str


@dataclass(frozen=True)
class Verdict:
    """The verdict on one standard of the run."""

    standard: str
    verdict: str
    reason: str


@dataclass(frozen=True)
class Defect:
    """A defect the reviewer noticed.

    Code or output contradicts the documented design, or code breaks a standard outside the
    documented entry points the standard concerns.

    Defects never change a verdict; they are reported to the tool's authors.
    """

    summary: str
    evidence: str
    standard: str | None = None
    """The code of the run's standard the defect breaks, if any."""


@dataclass(frozen=True)
class FeatureFinding:
    """What the reviewer found for one feature row of the run.

    ``implementation``, ``evidence`` (the implementing code) and ``documentation`` (where the
    tool documents it) are required when found, empty when not found, and optional when
    unclear, where ``note`` says why the reviewer could not decide.
    """

    label: str
    status: str
    implementation: str = ""
    evidence: str = ""
    documentation: str = ""
    note: str = ""

    def found(self) -> bool:
        """Return whether the reviewer found the feature."""
        return self.status == "found"

    def unclear(self) -> bool:
        """Return whether the reviewer could not decide."""
        return self.status == "unclear"


@dataclass(frozen=True)
class NewFeature:
    """A feature the reviewer found that no row of the run covers, with a proposed label."""

    label: str
    implementation: str
    evidence: str
    documentation: str

    def found(self) -> bool:
        """Return True: a new feature is listed only when found."""
        return True

    def unclear(self) -> bool:
        """Return False: a new feature is listed only when found."""
        return False


@dataclass(frozen=True)
class Review:
    """The machine-read block of a review report."""

    tool: str
    run: str
    components: tuple[ReviewedComponent, ...]
    harness: str
    model: str
    verdicts: tuple[Verdict, ...]
    not_run: tuple[str, ...]
    defects: tuple[Defect, ...] = ()
    features: tuple[FeatureFinding, ...] = ()
    new_features: tuple[NewFeature, ...] = ()

    def verdict(self, code: str) -> Verdict | None:
        """Return the verdict on standard ``code``, or None if the report has none."""
        for verdict in self.verdicts:
            if verdict.standard == code:
                return verdict
        return None

    def feature(self, label: str) -> FeatureFinding | NewFeature | None:
        """Return the finding for a feature row, or the new feature, with label ``label``."""
        for feature in (*self.features, *self.new_features):
            if feature.label == label:
                return feature
        return None

    def feature_labels_to_check(self) -> set[str]:
        """Return the found and proposed features the adversary is expected to check."""
        return {
            feature.label for feature in (*self.features, *self.new_features) if feature.found()
        }


@dataclass(frozen=True)
class ReviewedReport:
    """Which review an adversary review checked."""

    harness: str
    model: str


@dataclass(frozen=True)
class VerdictCheck:
    """An adversary's outcome for one verdict of the checked report."""

    standard: str
    outcome: str
    reason: str


@dataclass(frozen=True)
class FeatureCheck:
    """An adversary's outcome for one feature the checked report found, or proposed as new."""

    label: str
    outcome: str
    reason: str


@dataclass(frozen=True)
class AdversaryReview:
    """The machine-read block of an adversary review."""

    tool: str
    run: str
    harness: str
    model: str
    reviewed_report: ReviewedReport
    prompt_check: str
    verdict_checks: tuple[VerdictCheck, ...]
    feature_checks: tuple[FeatureCheck, ...]
    not_run: tuple[str, ...]

    def disputed(self) -> frozenset[str]:
        """Return the codes of the standards whose verdicts this review disputes."""
        return frozenset(
            check.standard for check in self.verdict_checks if check.outcome == "disputed"
        )

    def false_claims(self) -> frozenset[str]:
        """Return the labels of the found features this review found to be false claims."""
        return frozenset(
            check.label for check in self.feature_checks if check.outcome == "false claim"
        )


def front_matter(path: Path) -> dict[str, object]:
    """Return the YAML front matter of a Markdown file.

    Raises:
        QpdaError: If the file is missing, has no ``---`` delimited front matter, or the front
            matter is not a YAML mapping.
    """
    if not path.is_file():
        msg = f"{path}: file not found"
        raise QpdaError(msg)
    lines = path.read_text(encoding="utf-8").splitlines()
    if not lines or lines[0].rstrip() != "---":
        msg = f"{path}: no front matter; the file must start with a line '---'"
        raise QpdaError(msg)
    for end in range(1, len(lines)):
        if lines[end].rstrip() in ("---", "..."):
            return mapping(parse_yaml("\n".join(lines[1:end]), str(path)), f"{path}: front matter")
    msg = f"{path}: front matter is not closed by a line '---'"
    raise QpdaError(msg)


def qpda_header(path: Path, kind: str) -> dict[str, object]:
    """Return the ``qpda:`` block of a report's front matter.

    Args:
        path: The report file.
        kind: Required value of ``qpda.kind``: "review" or "adversary".

    Raises:
        QpdaError: If the block is missing, has another schema, or is of another kind.
    """
    where = f"{path}: qpda"
    header = mapping(field(front_matter(path), "qpda", str(path)), where)
    if integer(header, "schema", where) != REPORT_SCHEMA:
        msg = f"{where}.schema: unsupported schema {header['schema']!r}; expected {REPORT_SCHEMA}"
        raise QpdaError(msg)
    found = text(header, "kind", where)
    if found != kind:
        msg = f'{where}.kind: expected "{kind}", found "{found}"'
        raise QpdaError(msg)
    return header


def load_review(path: Path, partlist: Partlist) -> Review:
    """Read and validate the ``qpda:`` block of a review report.

    Args:
        path: The ``report.md`` file.
        partlist: Chapters and runs to validate the run, standards and feature labels against.

    Returns:
        The review.

    The optional ``defects``, ``features`` and ``new_features`` lists are empty when absent.
    Archived proposals remain readable if their labels have since become feature rows.

    Raises:
        QpdaError: If a key is missing, a verdict or feature status is not allowed, a standard
            or feature label does not belong to the run, a found feature has no implementation
            or evidence, or a feature label is duplicated within the report.
    """
    where = f"{path}: qpda"
    header = qpda_header(path, "review")
    run = partlist.run(text(header, "run", where))
    verdicts = tuple(
        Verdict(
            standard=_standard(item, label, run),
            verdict=one_of(text(item, "verdict", label), VERDICTS, f"{label}.verdict"),
            reason=text(item, "reason", label),
        )
        for item, label in mappings(header, "verdicts", where)
    )
    unique([verdict.standard for verdict in verdicts], "verdict for standard", where)
    features = tuple(
        _finding(item, label, run)
        for item, label in mappings(header, "features", where, optional=True)
    )
    new_features = tuple(
        _new_feature(item, label)
        for item, label in mappings(header, "new_features", where, optional=True)
    )
    unique([feature.label for feature in (*features, *new_features)], "finding for feature", where)
    return Review(
        tool=text(header, "tool", where),
        run=run.id,
        components=tuple(
            ReviewedComponent(
                name=text(item, "name", label),
                repository=text(item, "repository", label),
                version=text(item, "version", label),
                commit=text(item, "commit", label),
            )
            for item, label in mappings(header, "components", where)
        ),
        harness=text(header, "harness", where),
        model=text(header, "model", where),
        verdicts=verdicts,
        not_run=texts(header, "not_run", where, optional=True),
        defects=tuple(
            Defect(
                summary=text(item, "summary", label),
                evidence=text(item, "evidence", label),
                standard=None if item.get("standard") is None else _standard(item, label, run),
            )
            for item, label in mappings(header, "defects", where, optional=True)
        ),
        features=features,
        new_features=new_features,
    )


def load_adversary(path: Path, partlist: Partlist) -> AdversaryReview:
    """Read and validate the ``qpda:`` block of an adversary review.

    Args:
        path: The ``adversary.md`` file.
        partlist: Chapters and runs to validate the run and standards against.

    Returns:
        The adversary review.

    Raises:
        QpdaError: If a key is missing, an outcome value is not allowed, or a standard is not
            one of the run's.
    """
    where = f"{path}: qpda"
    header = qpda_header(path, "adversary")
    run = partlist.run(text(header, "run", where))
    reviewed = mapping(field(header, "reviewed_report", where), f"{where}.reviewed_report")
    verdict_checks = tuple(
        VerdictCheck(
            standard=_standard(item, label, run),
            outcome=one_of(text(item, "outcome", label), VERDICT_OUTCOMES, f"{label}.outcome"),
            reason=text(item, "reason", label),
        )
        for item, label in mappings(header, "verdict_checks", where)
    )
    unique([check.standard for check in verdict_checks], "check for standard", where)
    return AdversaryReview(
        tool=text(header, "tool", where),
        run=run.id,
        harness=text(header, "harness", where),
        model=text(header, "model", where),
        reviewed_report=ReviewedReport(
            harness=text(reviewed, "harness", f"{where}.reviewed_report"),
            model=text(reviewed, "model", f"{where}.reviewed_report"),
        ),
        prompt_check=one_of(
            text(header, "prompt_check", where), PROMPT_CHECKS, f"{where}.prompt_check"
        ),
        verdict_checks=verdict_checks,
        feature_checks=tuple(
            FeatureCheck(
                label=text(item, "label", label),
                outcome=one_of(text(item, "outcome", label), FEATURE_OUTCOMES, f"{label}.outcome"),
                reason=text(item, "reason", label),
            )
            for item, label in mappings(header, "feature_checks", where, optional=True)
        ),
        not_run=texts(header, "not_run", where, optional=True),
    )


def _standard(data: dict[str, object], where: str, run: Run) -> str:
    code = text(data, "standard", where)
    if code not in run.standard_codes():
        msg = (
            f"{where}.standard: {code!r} is not a standard of run {run.id!r} "
            f"(sections {', '.join(run.section_ids())})"
        )
        raise QpdaError(msg)
    return code


def _finding(data: dict[str, object], where: str, run: Run) -> FeatureFinding:
    label = text(data, "label", where)
    if label not in run.feature_labels():
        msg = (
            f"{where}.label: {label!r} is not a feature row of run {run.id!r}; "
            "list a feature without a row under new_features"
        )
        raise QpdaError(msg)
    status = one_of(text(data, "status", where), FEATURE_STATUSES, f"{where}.status")
    if status == "not found":
        return FeatureFinding(label, status)
    if status == "unclear":
        return FeatureFinding(
            label,
            status,
            optional_text(data, "implementation", where) or "",
            optional_text(data, "evidence", where) or "",
            optional_text(data, "documentation", where) or "",
            text(data, "note", where),
        )
    return FeatureFinding(
        label,
        status,
        text(data, "implementation", where),
        text(data, "evidence", where),
        text(data, "documentation", where),
    )


def _new_feature(data: dict[str, object], where: str) -> NewFeature:
    return NewFeature(
        text(data, "label", where),
        text(data, "implementation", where),
        text(data, "evidence", where),
        text(data, "documentation", where),
    )


def check_complete(
    review: Review,
    run: Run,
    pins: tuple[ReviewedComponent, ...],
    where: str,
    *,
    legacy_features: bool = True,
) -> None:
    """Check a fresh review against the current run and the resolved component pins."""
    missing = [code for code in run.standard_codes() if review.verdict(code) is None]
    if missing:
        msg = f"{where}: no verdict for {', '.join(missing)}"
        raise QpdaError(msg)
    labels = run.feature_labels() if legacy_features else ()
    known_proposals = set(labels).intersection(feature.label for feature in review.new_features)
    if known_proposals:
        msg = (
            f"{where}: {min(known_proposals)!r} is already a feature row of run {run.id!r}; "
            "list it under features"
        )
        raise QpdaError(msg)
    rows = [label for label in labels if review.feature(label) is None]
    if rows:
        msg = f"{where}: no entry for the feature rows {'; '.join(rows)}"
        raise QpdaError(msg)
    submitted = {component.name: component for component in review.components}
    expected_names = {pin.name for pin in pins}
    _check_items([c.name for c in review.components], expected_names, "component", where)
    for pin in pins:
        actual = submitted[pin.name]
        if _repository(actual.repository) != _repository(pin.repository):
            msg = f"{where}: component {pin.name!r} must use repository {pin.repository}"
            raise QpdaError(msg)
        if actual.version != pin.version or actual.commit != pin.commit:
            msg = (
                f"{where}: component {pin.name!r} must report version {pin.version!r} "
                f"at commit {pin.commit}"
            )
            raise QpdaError(msg)
    prefixes = tuple(f"{_repository(pin.repository)}/blob/{pin.commit}/" for pin in pins)
    for feature in (*review.features, *review.new_features):
        for link in (feature.evidence, feature.documentation):
            if link and not link.startswith(prefixes):
                msg = (
                    f"{where}: feature {feature.label!r}: {link} does not start with "
                    "<repository>/blob/<checked-out commit>/ of a reviewed component"
                )
                raise QpdaError(msg)


def _repository(url: str) -> str:
    return url.rstrip("/").removesuffix(".git")


def _check_items(actual: list[str], expected: set[str], what: str, where: str) -> None:
    unique(actual, what, where)
    missing = expected.difference(actual)
    extra = set(actual) - expected
    if missing or extra:
        msg = f"{where}: {what} mismatch: missing {sorted(missing)}, unexpected {sorted(extra)}"
        raise QpdaError(msg)


def check_adversary_complete(
    adversary: AdversaryReview, review: Review, prompt_passed: bool, where: str
) -> None:
    """Validate a new adversary report against the review and prompt check it received."""
    if adversary.reviewed_report != ReviewedReport(review.harness, review.model):
        msg = f"{where}: reviewed_report must identify {review.harness} / {review.model}"
        raise QpdaError(msg)
    prompt_check = "passed" if prompt_passed else "failed"
    if adversary.prompt_check != prompt_check:
        msg = f"{where}: prompt_check must match the recorded result ({prompt_check})"
        raise QpdaError(msg)
    _check_items(
        [check.standard for check in adversary.verdict_checks],
        {verdict.standard for verdict in review.verdicts},
        "verdict check",
        where,
    )
    _check_items(
        [check.label for check in adversary.feature_checks],
        review.feature_labels_to_check(),
        "feature check",
        where,
    )
