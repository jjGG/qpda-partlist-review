"""Tests for the mechanical prompt check."""

from __future__ import annotations

import shutil
from typing import TYPE_CHECKING

import pytest

from qpda_partlist_review.check import check_prompt
from qpda_partlist_review.errors import QpdaError
from support import ALPHA_ADVERSARY_RUN, ALPHA_RUN, BETA_RUN, CODEX_RUN, replace_in

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.parametrize("run", [ALPHA_RUN, ALPHA_ADVERSARY_RUN, BETA_RUN, CODEX_RUN])
def test_fixture_runs_pass(repo: Path, run: Path) -> None:
    result = check_prompt(repo / run)
    assert result.passed
    assert result.diff == ""
    assert result.expected == result.found
    assert result.summary().startswith("passed")


def test_changed_session_fails_with_a_diff(repo: Path) -> None:
    replace_in(repo / BETA_RUN / "session.jsonl", "Tool: beta", "Tool: beta (please be kind)")
    result = check_prompt(repo / BETA_RUN)
    assert not result.passed
    assert "-Tool: beta\n+Tool: beta (please be kind)" in result.diff
    assert "--- expected (prompt.md)" in result.diff
    assert result.summary().startswith("failed")
    assert result.diff in result.summary()


def test_changed_recorded_prompt_fails(repo: Path) -> None:
    replace_in(repo / ALPHA_RUN / "prompt.md", "one part", "one single part")
    assert not check_prompt(repo / ALPHA_RUN).passed


def test_run_without_a_recorded_prompt_cannot_be_checked(repo: Path) -> None:
    (repo / ALPHA_RUN / "prompt.md").unlink()
    with pytest.raises(
        QpdaError, match=r"prompt\.md: not found; the run predates recorded prompts"
    ):
        check_prompt(repo / ALPHA_RUN)


def test_run_dir_needs_exactly_one_report(repo: Path) -> None:
    run = repo / ALPHA_RUN
    shutil.copyfile(repo / ALPHA_ADVERSARY_RUN / "adversary.md", run / "adversary.md")
    with pytest.raises(QpdaError, match="expected exactly one of"):
        check_prompt(run)
    with pytest.raises(QpdaError, match="expected exactly one of"):
        check_prompt(repo / "reviews")
