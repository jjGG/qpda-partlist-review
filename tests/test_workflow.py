"""Tests for the default Snakemake review targets."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from importlib.util import find_spec
from typing import TYPE_CHECKING, Any

import pytest

from qpda_partlist_review.assemble import load_comparison
from qpda_partlist_review.workflow import (
    adversary_targets,
    codex_slots,
    default_review_targets,
    endpoint_slots,
    local_label_pattern,
    review_targets,
    reviewer,
    reviewers,
    run_args,
)
from support import ALPHA_ADVERSARY_RUN, ALPHA_RUN, BETA_RUN, CODEX_RUN, REPO_ROOT, replace_in

if TYPE_CHECKING:
    from pathlib import Path


def test_only_pi_runs_get_the_pi_agent_folder_as_an_option(monkeypatch: pytest.MonkeyPatch) -> None:

    config = {
        "pi_agent_dir": "/agents/pi",
        "models": [
            {"harness": "pi", "model": "local-qwen/qwen"},
            {"harness": "codex", "model": "gpt-6.2-sol"},
        ],
    }
    assert run_args(config, "pi-local-qwen-qwen").endswith("--pi-agent-dir /agents/pi")
    assert run_args(config, "codex-gpt-6-2-sol") == "--harness codex --model gpt-6.2-sol"


def test_default_targets_discover_new_tools_and_both_review_outputs(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:

    config = {
        "tools": "all",
        "models": [
            {"harness": "pi", "model": "local-qwen/qwen"},
            {"harness": "pi", "model": "local-deepseek/deepseek"},
            {"harness": "codex", "model": "gpt-6.2-sol"},
            {"harness": "claude-code", "model": "opus", "default_primary": False},
        ],
    }
    before = set(default_review_targets(repo, config))
    alpha = (repo / "tools/alpha.yaml").read_text(encoding="utf-8")
    (repo / "tools/new_tool.yaml").write_text(
        alpha.replace("tool: alpha", "tool: new_tool"), encoding="utf-8"
    )
    with (repo / "config/set_tools.tsv").open("a", encoding="utf-8") as table:
        table.write("qpda\tnew_tool\tmember\t\n")
    added = set(default_review_targets(repo, config)) - before
    assert added == {
        f"reviews/new_tool/{run}/{label}/{filename}"
        for run in ("general", "normalisation", "ui")
        for label in ("pi-local-qwen-qwen", "pi-local-deepseek-deepseek", "codex-gpt-6-2-sol")
        for filename in ("report.md", "session.jsonl")
    }
    assert "reviews/new_tool/ui/claude-code-opus/report.md" in review_targets(repo, config)


def test_review_grids_cover_the_tools_chapters_and_excluded_sections_too(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:

    replace_in(repo / "tools/alpha.yaml", "papers:", "excluded_sections: [QP2]\npapers:")
    replace_in(repo / "tools/beta.yaml", "chapters: [general, qp]", "chapters: [general]")
    config = {
        "tools": "all",
        "models": [
            {"harness": "codex", "model": "gpt-6.2-sol"},
            {"harness": "claude-code", "model": "opus", "default_primary": False},
        ],
        "adversary": True,
    }
    targets = [
        *default_review_targets(repo, config),
        *review_targets(repo, config),
        *adversary_targets(repo, config),
    ]
    assert "reviews/alpha/ui/claude-code-opus/report.md" in targets
    assert "reviews/beta/general/claude-code-opus/report.md" in targets
    assert not [target for target in targets if target.startswith("reviews/beta/ui/")]


@pytest.mark.usefixtures("verified")
def test_each_machine_runs_only_its_harnesses(repo: Path, monkeypatch: pytest.MonkeyPatch) -> None:

    config = {**GRID, "tools": ["alpha"], "adversary": True, "harnesses": ["claude-code"]}
    reviews = review_targets(repo, config)
    assert "reviews/alpha/general/claude-code-claude-opus-4-1/report.md" in reviews
    assert not [target for target in reviews if "/codex-" in target]
    # The Codex review of normalisation is in the round, so Claude checks it; the other runs wait.
    assert adversary_targets(repo, config) == [
        "reviews/alpha/normalisation/codex-gpt-6-2-sol/adversary/claude-code-claude-opus-4-1/adversary.md"
    ]
    config["harnesses"] = ["codex"]
    adversaries = adversary_targets(repo, config)
    assert "reviews/alpha/ui/pi-local-qwen-qwen/adversary/codex-gpt-6-2-sol/adversary.md" not in (
        adversaries
    )
    assert not [target for target in adversaries if "/adversary/pi-" in target]


GRID: dict[str, Any] = {
    "pi_agent_dir": "/agents/pi",
    "timeout_min": 30,
    "models": [
        {"harness": "pi", "model": "local-qwen/qwen", "local_endpoint": "qwen"},
        {"harness": "codex", "model": "gpt-6.2-sol"},
        {"harness": "claude-code", "model": "claude-opus-4-1"},
    ],
}


@pytest.mark.usefixtures("verified")
@pytest.mark.parametrize("missing", ["prompt.md", "session.jsonl", "report.md"])
def test_remote_checks_wait_for_all_review_inputs(repo: Path, missing: str) -> None:
    config = {**GRID, "tools": ["alpha"], "adversary": True, "harnesses": ["claude-code"]}
    assert adversary_targets(repo, config) == [
        f"{CODEX_RUN}/adversary/claude-code-claude-opus-4-1/adversary.md"
    ]
    (repo / CODEX_RUN / missing).unlink()
    assert adversary_targets(repo, config) == []


def test_job_labels_are_restricted_to_selected_harnesses() -> None:
    labels = [r.label for r in reviewers(GRID)]
    assert all(re.fullmatch(local_label_pattern(GRID), label) for label in labels)
    codex = local_label_pattern({**GRID, "harnesses": ["codex"]})
    assert [label for label in labels if re.fullmatch(codex, label)] == ["codex-gpt-6-2-sol"]
    empty = local_label_pattern({**GRID, "harnesses": []})
    assert not any(re.fullmatch(empty, label) for label in labels)


@pytest.mark.skipif(find_spec("snakemake") is None, reason="requires the workflow group")
def test_forcing_a_local_check_cannot_schedule_the_remote_reviewer(repo: Path) -> None:
    config = {**GRID, "tools": ["alpha"], "adversary": True, "harnesses": ["claude-code"]}
    (repo / "config/review-grid.yaml").write_text(json.dumps(config), encoding="utf-8")
    shutil.copy(REPO_ROOT / "workflow.smk", repo)
    (repo / "docs/assets/institutions").mkdir(parents=True)
    reviews = repo / "reviews"
    round_folder = reviews.rename(repo / "round")
    reviews.symlink_to(round_folder, target_is_directory=True)
    target = f"{CODEX_RUN}/adversary/claude-code-claude-opus-4-1/adversary.md"
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "snakemake",
            "-s",
            "workflow.smk",
            target,
            "--dry-run",
            "--forceall",
            "--printshellcmds",
            "--cores",
            "1",
        ],
        cwd=repo,
        text=True,
        capture_output=True,
        check=True,
    )
    plan = result.stdout + result.stderr
    assert "--harness claude-code" in plan
    assert "--harness codex" not in plan


@pytest.mark.skipif(find_spec("snakemake") is None, reason="requires the workflow group")
@pytest.mark.usefixtures("verified")
def test_site_refreshes_unselected_reports_with_no_local_jobs(repo: Path, tmp_path: Path) -> None:
    """Run the site target twice while the selected grid has no work."""
    config = {**GRID, "tools": ["alpha"], "harnesses": [], "adversary": True}
    (repo / "config/review-grid.yaml").write_text(json.dumps(config), encoding="utf-8")
    shutil.copy(REPO_ROOT / "workflow.smk", repo)
    reviews = repo / "reviews"
    reviews.symlink_to(reviews.rename(tmp_path / "round"), target_is_directory=True)
    profiler = repo / "src/qpda_partlist_review/profile.py"
    profiler.parent.mkdir(parents=True)
    profiler.touch()
    (repo / "tools/alpha.profile.json").write_text(
        json.dumps(
            {
                "schema": 1,
                "tool": "alpha",
                "measured_on": "2026-12-01",
                "components": [],
                "papers": [],
            }
        ),
        encoding="utf-8",
    )
    (repo / "Makefile").write_text(
        ".PHONY: docs\ndocs:\n\t" + sys.executable + " -c 'from pathlib import Path; "
        "from qpda_partlist_review.api import stage_site, write_export; "
        "stage_site(Path.cwd()); write_export(Path.cwd(),Path.cwd())'\n",
        encoding="utf-8",
    )
    page = repo / "docs/site-src" / BETA_RUN / "report.md"
    for present in (True, False):
        if not present:
            shutil.rmtree(repo / BETA_RUN)
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "snakemake",
                "-s",
                "workflow.smk",
                "all" if present else "site",
                "--cores",
                "1",
                "--printshellcmds",
            ],
            cwd=repo,
            capture_output=True,
            text=True,
            check=True,
        )
        assert "qpdac run" not in result.stderr
        assert page.exists() == present
        data = json.loads((repo / "qpdac.json").read_text(encoding="utf-8"))
        assert any(review["tool"] == "beta" for review in data["reviews"]) == present


def test_an_unknown_run_label_names_the_review_grid() -> None:
    with pytest.raises(
        ValueError, match=r"no model in config/review-grid\.yaml has the run label 'codex-gpt-5'"
    ):
        reviewer(GRID, "codex-gpt-5")


def test_run_args_carry_the_timeout_and_the_effort() -> None:
    assert run_args(
        {**GRID, "models": [{"harness": "claude-code", "model": "opus", "effort": "high"}]},
        "claude-code-opus",
    ) == ("--harness claude-code --model opus --timeout-min 30 --effort high")
    assert run_args(GRID, "pi-local-qwen-qwen") == (
        "--harness pi --model local-qwen/qwen --timeout-min 30 --pi-agent-dir /agents/pi"
    )


def test_only_codex_runs_take_a_codex_slot() -> None:
    assert [codex_slots(GRID, r.label) for r in reviewers(GRID)] == [0, 1, 0]


def test_only_runs_on_the_named_endpoint_take_its_slot() -> None:
    assert [endpoint_slots(GRID, r.label, "qwen") for r in reviewers(GRID)] == [1, 0, 0]
    assert [endpoint_slots(GRID, r.label, "deepseek") for r in reviewers(GRID)] == [0, 0, 0]


def test_no_adversary_reviews_unless_asked_and_with_a_second_reviewer(repo: Path) -> None:
    config = {"tools": ["alpha"], "models": GRID["models"]}
    assert review_targets(repo, config)
    assert adversary_targets(repo, config) == []
    assert adversary_targets(repo, {**config, "adversary": False}) == []
    single = {**config, "adversary": True, "models": GRID["models"][:1]}
    assert adversary_targets(repo, single) == []
    assert adversary_targets(repo, {**config, "adversary": True})


@pytest.mark.usefixtures("verified")
@pytest.mark.parametrize("gemini_first", [True, False])
def test_grid_runs_gemini_on_either_side_of_an_adversary_pair(
    gemini_repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, gemini_first: bool
) -> None:
    """Exercise the real review -> adversary dependency with two fake CLIs."""
    root = gemini_repo
    reviews = root / "reviews"
    source = reviews.rename(tmp_path / "fixtures")
    folder = tmp_path / "round"
    folder.mkdir()
    reviews.symlink_to(folder, target_is_directory=True)
    (root / ".venv").symlink_to(REPO_ROOT / ".venv", target_is_directory=True)
    primary = source / ALPHA_RUN.relative_to("reviews") / "report.md"
    check = source / ALPHA_ADVERSARY_RUN.relative_to("reviews") / "adversary.md"
    agy, claude = (primary, check) if gemini_first else (check, primary)
    monkeypatch.setenv("EXAMPLE", str(agy))
    monkeypatch.setenv("AGY_REPORT_NAME", agy.name)
    monkeypatch.setenv("FAKE_REPORT", str(claude))
    monkeypatch.setenv("FAKE_REPORT_NAME", claude.name)
    models = [{"harness": "gemini", "model": "gemini-test"}, GRID["models"][-1]]
    config = {**GRID, "tools": ["alpha"], "models": models, "adversary": True}
    (root / "config/review-grid.yaml").write_text(json.dumps(config), encoding="utf-8")
    first, second = [r.label for r in reviewers(config)]
    if not gemini_first:
        first, second = second, first
    target = f"reviews/alpha/normalisation/{first}/adversary/{second}/adversary.md"
    assert target in adversary_targets(root, config)
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "snakemake",
            "-s",
            "workflow.smk",
            target,
            "-j",
            "1",
            "--printshellcmds",
        ],
        cwd=root,
        text=True,
        capture_output=True,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    comparison = load_comparison(root)
    assert not comparison.issues
    (review,) = comparison.runs
    assert review.label == first
    assert [a.label for a in review.adversaries] == [second]
    if gemini_first:
        assert 'read {"path": "src"}' in (root / target).with_name("prompt.md").read_text()
