"""Check report contracts, separately from feature discovery and chapter scoring."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING

import pytest

from qpda_partlist_review.clones import Clone
from qpda_partlist_review.errors import QpdaError
from qpda_partlist_review.feature_checks import validate_check

if TYPE_CHECKING:
    from pathlib import Path

PIN = Clone("lib", "https://example.org/lib", "v1", "a" * 40)
URL = f"{PIN.repository}/blob/{PIN.commit}/"
CSV = {
    "claim": "features:1",
    "verdict": "contradicted",
    "reason": "The CSV branch raises NotImplementedError.",
    "evidence": URL + "lib.py#L2",
    "correction": "Remove CSV support.",
}


@pytest.mark.parametrize(
    ("value", "problem"),
    [
        ("no JSON", "JSON object"),
        ("", "Missing verdicts"),
        (json.dumps(CSV | {"verdict": "maybe"}), "maybe"),
        (json.dumps(CSV | {"claim": "features:3"}), "unknown claim"),
        (json.dumps(CSV | {"reason": ""}), "reason"),
        (json.dumps(CSV | {"correction": ""}), "correction"),
        (json.dumps(CSV | {"evidence": "https://example.org/other"}), "repository"),
        ((json.dumps(CSV) + "\n") * 2, "Duplicate"),
    ],
)
def test_reject_invalid(tmp_path: Path, value: str, problem: str) -> None:
    report = tmp_path / "adversary.md"
    report.write_text(value)
    with pytest.raises(QpdaError, match=problem):
        validate_check(report, (PIN,), {"features:1": {}}, tmp_path)


def test_semantic_examples(tmp_path: Path) -> None:
    source = tmp_path / "lib"
    source.mkdir()
    (source / "lib.py").write_text(
        'def export(format="csv"):\n    if format=="csv": raise NotImplementedError\n'
    )
    (source / "lib.R").write_text(
        'save <- function(x) UseMethod("save")\nsave.table <- function(x) write.csv(x)\n'
    )
    report = tmp_path / "adversary.md"
    findings = [
        CSV,
        {
            "claim": "public_api:1",
            "verdict": "confirmed",
            "reason": "save.table dispatches to write.csv.",
            "evidence": URL + "lib.R#L1-L2",
            "correction": "",
        },
        {
            "claim": "new_features:1",
            "verdict": "insufficient evidence",
            "reason": "Dispatch for matrices is unresolved.",
            "evidence": URL + "lib.R#L1",
            "correction": "",
        },
    ]
    report.write_text("\n".join(map(json.dumps, findings)))
    claims = {
        "features:1": {"call": "export(format='csv')"},
        "public_api:1": {"call": "save(table)"},
        "new_features:1": {"call": "save(matrix)"},
    }
    checks = validate_check(report, (PIN,), claims, tmp_path)
    assert [v["verdict"] for v in checks.values()] == [
        "contradicted",
        "confirmed",
        "insufficient evidence",
    ]
