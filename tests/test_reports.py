"""Tests for reading the qpda block of review and adversary reports."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from qpda_partlist_review.errors import QpdaError
from qpda_partlist_review.partlist import load_partlist
from qpda_partlist_review.reports import (
    Defect,
    FeatureFinding,
    NewFeature,
    ReviewedComponent,
    check_adversary_complete,
    check_complete,
    front_matter,
    load_adversary,
    load_review,
)
from support import ALPHA_ADVERSARY_RUN, ALPHA_RUN, BETA_RUN, CODEX_RUN, replace_in

if TYPE_CHECKING:
    from pathlib import Path

ALPHA_BLOB = "https://example.org/alpha/alphalib/blob/a1b2c3d4e5f60718293a4b5c6d7e8f9012345678"
ALPHA_PINS = (
    ReviewedComponent(
        "alphalib",
        "https://example.org/alpha/alphalib",
        "v1.2.0",
        "a1b2c3d4e5f60718293a4b5c6d7e8f9012345678",
    ),
    ReviewedComponent(
        "alphaapp",
        "https://example.org/alpha/alphaapp",
        "0123456789abcdef0123456789abcdef01234567",
        "0123456789abcdef0123456789abcdef01234567",
    ),
)


def test_load_review(repo: Path) -> None:
    review = load_review(repo / ALPHA_RUN / "report.md", load_partlist(repo))
    assert (review.tool, review.run) == ("alpha", "normalisation")
    assert review.harness == "claude-code 2.1.309"
    assert review.model == "claude-opus-4-1"
    assert review.components[0].commit == "a1b2c3d4e5f60718293a4b5c6d7e8f9012345678"
    assert [v.verdict for v in review.verdicts] == ["Y", "Y", "N", "NA"]
    assert review.verdict("QP1.2") is not None
    assert review.not_run == ("Tests: R dependencies not installable offline",)
    assert review.defects == ()


def test_review_with_features_found_and_new(repo: Path) -> None:
    review = load_review(repo / ALPHA_RUN / "report.md", load_partlist(repo))
    assert [f.label for f in review.features] == [
        "choice among several normalisation methods",
        "median centring",
    ]
    assert review.feature("median centring") == FeatureFinding(
        label="median centring",
        status="found",
        implementation='normalise(method = "median")',
        evidence=f"{ALPHA_BLOB}/R/normalise.R#L10-L20",
        documentation=f"{ALPHA_BLOB}/vignettes/normalise.Rmd#L5-L9",
    )
    new = review.feature("robust z-score")
    assert isinstance(new, NewFeature)
    assert new.found()
    assert not new.unclear()
    assert review.feature("quantile normalisation") is None


def test_feature_not_found_has_no_implementation(repo: Path) -> None:
    review = load_review(repo / CODEX_RUN / "report.md", load_partlist(repo))
    finding = review.feature("median centring")
    assert isinstance(finding, FeatureFinding)
    assert finding == FeatureFinding("median centring", "not found")
    assert not finding.found()
    assert not finding.unclear()
    unclear = review.feature("choice among several normalisation methods")
    assert isinstance(unclear, FeatureFinding)
    assert unclear.unclear()
    assert unclear.implementation == "normalise(method = ...)"
    assert unclear.evidence == ""
    assert unclear.note.startswith("The method argument exists")
    assert review.new_features == ()


def test_review_without_a_verdict_for_a_standard(repo: Path) -> None:
    review = load_review(repo / BETA_RUN / "report.md", load_partlist(repo))
    assert review.verdict("QP1.3") is None
    assert review.not_run == ()


def test_review_with_defects(repo: Path) -> None:
    review = load_review(repo / CODEX_RUN / "report.md", load_partlist(repo))
    assert len(review.defects) == 2
    assert review.defects[0] == Defect(
        summary='normalise(method = "median") drops samples that are all NA without a warning',
        evidence="https://example.org/alpha/alphalib/blob/a1b2c3d4e5f60718293a4b5c6d7e8f9012345678"
        "/R/normalise.R#L12-L14",
        standard="QP1.0",
    )
    assert review.defects[1].standard is None
    replace_in(repo / CODEX_RUN / "report.md", "      standard: QP1.0", "      standard: null")
    assert (
        load_review(repo / CODEX_RUN / "report.md", load_partlist(repo)).defects[0].standard is None
    )
    replace_in(repo / CODEX_RUN / "report.md", "  defects:\n", "  defects: []\n  other:\n")
    assert load_review(repo / CODEX_RUN / "report.md", load_partlist(repo)).defects == ()


def test_load_adversary(repo: Path) -> None:
    adversary = load_adversary(repo / ALPHA_ADVERSARY_RUN / "adversary.md", load_partlist(repo))
    assert adversary.reviewed_report.harness == "claude-code 2.1.309"
    assert adversary.prompt_check == "passed"
    assert adversary.disputed() == frozenset({"QP1.2"})
    assert adversary.false_claims() == frozenset({"robust z-score"})
    assert adversary.not_run == ("none",)


@pytest.mark.parametrize(
    ("old", "new", "message"),
    [
        (
            'verdict: "Y"',
            'verdict: "partial"',
            r'verdict: "partial" is not one of "Y", "N", "NA"',
        ),
        (
            "standard: QP1.0",
            "standard: G1.0",
            r"'G1\.0' is not a standard of run 'normalisation' \(sections QP1\)",
        ),
        ("standard: QP1.2", "standard: QP1.0", "duplicate verdict for standard"),
        (
            "    - label: median centring\n",
            "    - label: quantile normalisation\n",
            "'quantile normalisation' is not a feature row of run 'normalisation'",
        ),
        (
            "    - label: median centring\n",
            "    - label: choice among several normalisation methods\n",
            "duplicate finding for feature",
        ),
        ('status: "found"', 'status: "partly"', r'status: "partly" is not one of "found"'),
        (
            '      implementation: normalise(method = "median")\n',
            "",
            r"features\[1\]: missing key 'implementation'",
        ),
        (
            "    - label: robust z-score",
            "    - label: median centring",
            "duplicate finding for feature 'median centring'",
        ),
        (
            "  not_run:",
            "  defects:\n    - summary: x\n  not_run:",
            r"defects\[0\]: missing key 'evidence'",
        ),
        (
            "  not_run:",
            "  defects:\n    - summary: x\n      evidence: y\n      standard: QP2.0\n  not_run:",
            r"defects\[0\]\.standard: 'QP2\.0' is not a standard of run 'normalisation'",
        ),
        ("  kind: review", "  kind: adversary", 'expected "review", found "adversary"'),
        ("  schema: 2", "  schema: 1", "unsupported schema 1"),
        ("  run: normalisation", "  run: io", "unknown run 'io'"),
        ("qpda:", "other:", "missing key 'qpda'"),
        ("---\ntitle", "title", "no front matter"),
    ],
)
def test_invalid_review_is_rejected(repo: Path, old: str, new: str, message: str) -> None:
    path = repo / ALPHA_RUN / "report.md"
    replace_in(path, old, new)
    with pytest.raises(QpdaError, match=message):
        load_review(path, load_partlist(repo))


@pytest.mark.parametrize(
    ("old", "new", "message"),
    [
        (
            'outcome: "disputed"',
            'outcome: "refuted"',
            '"refuted" is not one of "confirmed", "disputed"',
        ),
        (
            'outcome: "false claim"',
            'outcome: "wrong"',
            '"wrong" is not one of "confirmed", "false claim"',
        ),
        (
            'prompt_check: "passed"',
            'prompt_check: "maybe"',
            '"maybe" is not one of "passed", "failed"',
        ),
        ("standard: QP1.3", "standard: QP2.0", "not a standard of run"),
        ("standard: QP1.3", "standard: QP1.0", "duplicate check for standard"),
    ],
)
def test_invalid_adversary_is_rejected(repo: Path, old: str, new: str, message: str) -> None:
    path = repo / ALPHA_ADVERSARY_RUN / "adversary.md"
    replace_in(path, old, new)
    with pytest.raises(QpdaError, match=message):
        load_adversary(path, load_partlist(repo))


def test_front_matter_must_be_closed(tmp_path: Path) -> None:
    path = tmp_path / "report.md"
    path.write_text("---\ntitle: x\n", encoding="utf-8")
    with pytest.raises(QpdaError, match="not closed"):
        front_matter(path)


def test_front_matter_may_end_with_dots(tmp_path: Path) -> None:
    path = tmp_path / "report.md"
    path.write_text("---\ntitle: x\n...\nbody\n", encoding="utf-8")
    assert front_matter(path) == {"title": "x"}


def test_empty_and_missing_reports(tmp_path: Path) -> None:
    path = tmp_path / "report.md"
    with pytest.raises(QpdaError, match="file not found"):
        front_matter(path)
    path.write_text("", encoding="utf-8")
    with pytest.raises(QpdaError, match="no front matter"):
        front_matter(path)


def _check(repo: Path, run: Path) -> None:
    partlist = load_partlist(repo)
    report = repo / run / "report.md"
    check_complete(
        load_review(report, partlist), partlist.run("normalisation"), ALPHA_PINS, "report"
    )


def test_complete_review_passes(repo: Path) -> None:
    _check(repo, ALPHA_RUN)


def test_fresh_review_must_report_an_accepted_feature_as_a_row(repo: Path) -> None:
    with (repo / "config/features.tsv").open("a", encoding="utf-8") as stream:
        stream.write("QP1\trobust_z_score\trobust z-score\t\tstandard\t\t\t\n")
    with pytest.raises(QpdaError, match="'robust z-score' is already a feature row"):
        _check(repo, ALPHA_RUN)


@pytest.mark.parametrize(
    ("old", "new", "message"),
    [
        (
            '    - standard: QP1.3\n      verdict: "NA"\n'
            '      reason: "Normalisation reports no uncertainty. See 3."\n',
            "",
            "no verdict for QP1.3",
        ),
        ("name: alphaapp", "name: other", "component mismatch.*alphaapp.*other"),
        ("name: alphaapp", "name: alphalib", "duplicate component 'alphalib'"),
        (
            "    - name: alphaapp\n"
            "      repository: https://example.org/alpha/alphaapp\n"
            '      version: "0123456789abcdef0123456789abcdef01234567"\n'
            '      commit: "0123456789abcdef0123456789abcdef01234567"\n',
            "",
            "component mismatch.*missing.*alphaapp",
        ),
        (
            "repository: https://example.org/alpha/alphalib",
            "repository: https://example.org/other/alphalib",
            "alphalib.*must use repository",
        ),
        ("commit: a1b2c3d4e5f60718293a4b5c6d7e8f9012345678", "commit: v1.2.0", "at commit a1b2"),
        ("version: v1.2.0", "version: v1.3.0", "must report version 'v1.2.0'"),
        (
            "alphalib/blob/a1b2c3d4e5f60718293a4b5c6d7e8f9012345678/R/normalise.R#L10-L20",
            "alphalib/blob/main/R/normalise.R#L10-L20",
            "feature 'median centring': .* does not start with",
        ),
    ],
)
def test_incomplete_or_unpinned_review_is_rejected(
    repo: Path, old: str, new: str, message: str
) -> None:
    replace_in(repo / ALPHA_RUN / "report.md", old, new)
    with pytest.raises(QpdaError, match=message):
        _check(repo, ALPHA_RUN)


def test_review_without_a_feature_row_is_rejected(repo: Path) -> None:
    report = repo / CODEX_RUN / "report.md"
    replace_in(report, '    - label: median centring\n      status: "not found"\n', "")
    with pytest.raises(QpdaError, match="no entry for the feature rows median centring"):
        _check(repo, CODEX_RUN)


@pytest.mark.parametrize(
    ("old", "new", "message"),
    [
        ("label: robust z-score", "label: median centring", "duplicate feature check"),
        ("label: robust z-score", "label: unexpected", "feature check mismatch.*unexpected"),
        (
            '    - standard: QP1.2\n      outcome: "disputed"\n'
            '      reason: "Raw values are kept in slot raw. See 2."\n',
            "",
            "verdict check mismatch.*QP1.2",
        ),
        ("model: claude-opus-4-1", "model: different-model", "reviewed_report must identify"),
    ],
)
def test_fresh_adversary_checks_match_target(repo: Path, old: str, new: str, message: str) -> None:
    partlist = load_partlist(repo)
    review = load_review(repo / ALPHA_RUN / "report.md", partlist)
    path = repo / ALPHA_ADVERSARY_RUN / "adversary.md"
    replace_in(path, old, new)
    adversary = load_adversary(path, partlist)
    with pytest.raises(QpdaError, match=message):
        check_adversary_complete(adversary, review, True, str(path))


def test_unclear_feature_needs_a_note(repo: Path) -> None:
    report = repo / CODEX_RUN / "report.md"
    replace_in(report, '      note: "The method argument', '      other: "The method argument')
    with pytest.raises(QpdaError, match=r"features\[0\]: missing key 'note'"):
        load_review(report, load_partlist(repo))
