"""Tests for assembling the comparison: which tools, runs and reviews it shows."""

from __future__ import annotations

import shutil
from typing import TYPE_CHECKING

import pytest

from qpda_partlist_review.assemble import (
    AdversaryRun,
    adversary_findings,
    load_comparison,
    short_name,
)
from qpda_partlist_review.errors import QpdaError
from qpda_partlist_review.reports import load_adversary
from support import ALPHA_ADVERSARY_RUN, ALPHA_RUN, BETA_RUN, CODEX_RUN, replace_in

pytestmark = pytest.mark.usefixtures("verified")

if TYPE_CHECKING:
    from pathlib import Path


def test_comparison_holds_the_runs_of_active_tools_by_part(repo: Path) -> None:
    comparison = load_comparison(repo)
    assert [entry.tool for entry in comparison.entries] == ["alpha", "beta"]
    assert [run.path.parent for run in comparison.runs] == [ALPHA_RUN, CODEX_RUN, BETA_RUN]
    assert set(comparison.profiles) == {"alpha", "beta"}


def test_repository_without_reviews(repo: Path) -> None:
    shutil.rmtree(repo / "reviews")
    assert load_comparison(repo).runs == ()


def test_chapters_a_tool_leaves_out_leave_their_reviews_out(repo: Path) -> None:
    replace_in(repo / "tools/alpha.yaml", "chapters: [general, qp]", "chapters: [general]")
    assert [run.path.parent for run in load_comparison(repo).runs] == [BETA_RUN]


def test_excluded_sections_keep_their_reviews(repo: Path) -> None:
    replace_in(repo / "tools/alpha.yaml", "papers:", "excluded_sections: [QP1]\npapers:")
    assert len(load_comparison(repo).runs) == 3


def test_archived_tools_are_excluded_from_the_comparison(repo: Path) -> None:
    archived = repo / "tools/archived"
    archived.mkdir()
    (repo / "tools/beta.yaml").rename(archived / "beta.yaml")
    replace_in(repo / "config/set_tools.tsv", "qpda\tbeta\tmember\t\n", "")
    comparison = load_comparison(repo)
    assert [entry.tool for entry in comparison.entries] == ["alpha"]
    assert all(run.review.tool == "alpha" for run in comparison.runs)


def test_misfiled_report_is_rejected(repo: Path) -> None:
    misfiled = repo / "reviews" / "beta" / "normalisation" / "claude-code-x"
    shutil.copytree(repo / ALPHA_RUN, misfiled)
    (issue,) = load_comparison(repo).issues
    assert "reports on alpha/normalisation but is filed under beta" in issue.reason


def test_reviews_need_a_tool_entry(repo: Path) -> None:
    (repo / "tools" / "beta.yaml").unlink()
    with pytest.raises(QpdaError, match="reviews of beta have no tool entry"):
        load_comparison(repo)


def test_adversary_findings_count_disputes_and_false_claims(repo: Path) -> None:
    (run,) = [run for run in load_comparison(repo).runs if run.path.parent == ALPHA_RUN]
    (adversary,) = run.adversaries
    assert adversary_findings(adversary, run.review) == [
        "1 of 4 verdicts disputed",
        "1 false feature claim",
        "1 unchecked feature",
    ]


def test_adversary_findings_name_a_failed_prompt_check_and_unchecked_verdicts(repo: Path) -> None:
    adversary_report = repo / ALPHA_ADVERSARY_RUN / "adversary.md"
    replace_in(adversary_report, 'prompt_check: "passed"', 'prompt_check: "failed"')
    replace_in(
        adversary_report,
        '    - standard: QP1.3\n      outcome: "confirmed"\n'
        '      reason: "No uncertainty in this part. See 3."\n',
        "",
    )
    replace_in(adversary_report, 'outcome: "false claim"', 'outcome: "confirmed"')
    replace_in(adversary_report, 'outcome: "not checked"', 'outcome: "confirmed"')
    comparison = load_comparison(repo)
    (run,) = [run for run in comparison.runs if run.path.parent == ALPHA_RUN]
    assert not run.adversaries
    assert len(comparison.issues) == 1
    adversary = AdversaryRun(
        ALPHA_ADVERSARY_RUN.name,
        adversary_report,
        load_adversary(adversary_report, comparison.partlist),
    )
    assert adversary_findings(adversary, run.review) == [
        "1 of 3 verdicts disputed",
        "prompt check failed",
        "1 unchecked verdict",
    ]


@pytest.mark.parametrize(
    ("implementation", "name"),
    [
        ("impute_from_model() with group means", "impute_from_model()"),
        ("DataSet.preprocess(imputation = 'knn') via Preprocess._imputation", "DataSet.preprocess"),
        ('impute.counts(method = "missForest" | "kNN")', "impute.counts"),
        ("alphastats.loader.DIANNLoader (report.pg_matrix.tsv)", "alphastats.loader.DIANNLoader"),
        ('normalization = "quantile" (sklearn QuantileTransformer)', "normalization"),
        ("double imputation; randomize.missing.values(group.column)", "randomize.missing.values"),
        ("console script `alphastats gui` (alphastats.gui.gui.run)", "alphastats.gui.gui.run"),
        ("LFQData$remove_decoys() drops decoys", "LFQData$remove_decoys()"),
        (
            "Docker image ftwkoopmans/msdap installs msdap_1.2.3.tar.gz",
            "Docker image ftwkoopmans/msdap…",
        ),
        ("Streamlit Results page", "Streamlit Results page"),
        ('"quoted_name" then plain words', '"quoted_name" then plain words'),
        ("x == y and limma::lmFit", "limma::lmFit"),
    ],
)
def test_short_name(implementation: str, name: str) -> None:
    assert short_name(implementation) == name
