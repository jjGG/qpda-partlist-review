"""Tests for reading and writing run.json."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING

import pytest

from qpda_partlist_review.errors import QpdaError
from qpda_partlist_review.runinfo import RunInfo, load_run_info, write_run_info
from support import ALPHA_RUN, CODEX_RUN, DATA

if TYPE_CHECKING:
    from pathlib import Path


def test_fixture_run_info() -> None:
    info = load_run_info(DATA / "repo" / CODEX_RUN)
    assert info == RunInfo(
        harness="codex",
        harness_version="0.174.0",
        model="gpt-6.2-sol",
        started="2026-12-08T09:00:00Z",
        duration_s=312.4,
        cost_usd=None,
        tokens={
            "input_tokens": 120000,
            "cached_input_tokens": 100000,
            "output_tokens": 9000,
            "reasoning_output_tokens": 2000,
        },
        prompt_check="passed",
    )
    assert info is not None
    assert info.harness_label() == "codex 0.174.0"


def test_run_without_run_info() -> None:
    assert load_run_info(DATA / "repo" / ALPHA_RUN) is None


def test_written_run_info_reads_back(tmp_path: Path) -> None:
    info = RunInfo("claude-code", None, "opus", "2026-12-08T09:00:00Z", 3, 0.5, None, "failed")
    write_run_info(tmp_path / "run.json", info)
    assert load_run_info(tmp_path) == info
    assert info.harness_label() == "claude-code"


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"duration_s": True}, "duration_s: expected a number"),
        ({"cost_usd": "1 USD"}, "cost_usd: expected a number"),
        ({"tokens": [1]}, "tokens: expected a mapping"),
        ({"prompt_check": "maybe"}, '"maybe" is not one of "passed", "failed"'),
        ({"harness_version": 1}, "harness_version: expected a string"),
    ],
)
def test_invalid_run_info_is_rejected(
    tmp_path: Path, change: dict[str, object], message: str
) -> None:
    data = json.loads((DATA / "repo" / CODEX_RUN / "run.json").read_text(encoding="utf-8"))
    (tmp_path / "run.json").write_text(json.dumps(data | change), encoding="utf-8")
    with pytest.raises(QpdaError, match=message):
        load_run_info(tmp_path)


def test_run_info_must_be_json(tmp_path: Path) -> None:
    (tmp_path / "run.json").write_text("{", encoding="utf-8")
    with pytest.raises(QpdaError, match="invalid JSON"):
        load_run_info(tmp_path)
