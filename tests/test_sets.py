"""Set membership, shared reports, scoring scope and job selection."""

from __future__ import annotations

import json
import shutil
from typing import TYPE_CHECKING, Any

import pytest

from qpda_partlist_review.assemble import load_comparison
from qpda_partlist_review.errors import QpdaError
from qpda_partlist_review.export import export_data
from qpda_partlist_review.prompts import render_prompt
from qpda_partlist_review.sets import load_registry
from qpda_partlist_review.workflow import adversary_targets, review_targets, tool_ids, tool_runs
from support import ALPHA_RUN, CODEX_RUN, REPO_ROOT, replace_in

if TYPE_CHECKING:
    from pathlib import Path


def _add(repo: Path, table: str, row: str) -> None:
    with (repo / f"config/{table}.tsv").open("a", encoding="utf-8") as target:
        target.write(row + "\n")


def _overlap(repo: Path) -> None:
    _add(repo, "sets", "second\tSecond\tAnother question?\t0")
    _add(repo, "set_chapters", "second\tqp")
    _add(repo, "set_tools", "second\talpha\tmember\t")


def test_registered_comparisons() -> None:
    registry = load_registry(REPO_ROOT)
    assert len(registry.entries) == 39
    assert sum(len(g.members) for g in registry.sets) == 40
    names = (None, "data_import", "ropensci_stats", "all")
    assert [len(registry.select(s)) for s in names] == [58, 15, 97, 168]
    qpda, imports, _ = registry.sets
    assert qpda.chapters == ("general", "eda", "regression", "unsupervised", "qp")
    assert all(run.id != "sp" for _, run in registry.select("qpda"))
    assert sum(run.id == "sp" for _, run in registry.select("data_import")) == 5
    assert qpda.pairs() & imports.pairs() == {
        ("proteobridge", run) for run in ("general_docs_tests", "general_code")
    }
    assert imports.chapters == ("sp", "general")
    assert {m.tool for m in imports.members if m.role == "reference" and m.review_url} == {
        "treeio",
        "lightr",
        "plater",
    }
    entries = {e.tool: e for e in registry.entries}
    assert entries["apb2"].components == entries["proteobridge"].components[:1]
    for name, count in (("qpda", 77), ("data_import", 89)):
        total = sum(
            len(section.standards)
            for tool, run in registry.select(name)
            if tool.tool == "proteobridge"
            for section in run.sections
            if section.id not in tool.excluded_sections
        )
        assert total == count


def test_ropensci_stats_compares_standalone_prolfqua_with_approved_packages() -> None:
    registry = load_registry(REPO_ROOT)
    stats = next(s for s in registry.sets if s.id == "ropensci_stats")
    entries = {e.tool: e for e in registry.entries}
    assert entries["prolfqua_r"].components == entries["prolfqua"].components[:1]
    assert [m.tool for m in stats.members if m.role == "member"] == ["prolfqua_r"]
    refs = [m for m in stats.members if m.role == "reference"]
    assert len(refs) == len({m.review_url for m in refs}) == 26
    issues = "https://github.com/ropensci/software-review/issues/"
    assert all(m.review_url and m.review_url.startswith(issues) for m in refs)
    assert all(m.runs[:2] == ("general_docs_tests", "general_code") for m in stats.members)
    assert all("sp" in m.runs for m in stats.members)
    assert {m.tool for m in stats.members if "unsupervised" in m.runs} == {
        "canaper",
        "dfms",
        "quadratik",
    }
    assert {m.tool for m in stats.members if "eda" in m.runs} == {
        "prolfqua_r",
        "concstats",
        "gigs",
        "partialling_out",
        "predictnmb",
        "priorsense",
        "stochlab",
    }
    assert {m.tool for m in stats.members if "regression" in m.runs} == {
        "prolfqua_r",
        "dynamite",
        "galamm",
        "glmmcosinor",
        "hdcuremodels",
        "melt",
    }


def test_suite_gains_three_runs_when_added_to_the_downstream_comparison(tmp_path: Path) -> None:
    for directory in ("config", "tools"):
        shutil.copytree(REPO_ROOT / directory, tmp_path / directory)
    roster = tmp_path / "config/set_tools.tsv"
    replace_in(roster, "qpda\tproteobridge\tmember\t\n", "")
    before = load_registry(tmp_path)
    _add(tmp_path, "set_tools", "qpda\tproteobridge\tmember\t")
    after = load_registry(tmp_path)
    added = set(after.select("all")) - set(before.select("all"))
    assert {(entry.tool, run.id) for entry, run in added} == {
        ("proteobridge", name)
        for name in ("data_preparation", "statistical_model", "use_and_tracing")
    }


def test_changing_membership_reuses_the_intersection(repo: Path) -> None:
    config: dict[str, Any] = {"tools": "all", "comparison_set": "all"}
    prompt = render_prompt(repo, "review", "alpha", "normalisation")
    before = tool_runs(repo, config)
    _overlap(repo)
    assert tool_runs(repo, config) == before
    assert tool_ids(repo, config) == ["alpha", "beta"]
    other = {**config, "comparison_set": "second"}
    assert tool_runs(repo, other) == [("alpha", "normalisation"), ("alpha", "ui")]
    assert tool_ids(repo, {**other, "tools": ["beta"]}) == []
    replace_in(repo / "config/set_tools.tsv", "second\talpha\tmember", "second\talpha\treference")
    assert render_prompt(repo, "review", "alpha", "normalisation") == prompt
    replace_in(repo / "config/set_tools.tsv", "qpda\talpha\tmember\t\n", "")
    assert set(before) - set(tool_runs(repo, config)) == {("alpha", "general")}
    assert tool_ids(repo, {"tools": "all"}) == ["beta"]
    _add(repo, "set_tools", "qpda\talpha\tmember\t")
    assert tool_runs(repo, config) == before


@pytest.mark.parametrize(
    "case",
    [
        "unknown",
        "archived",
        "orphan",
        "empty",
        "no-chapter",
        "no-default",
        "all",
        "duplicate",
        "bad-role",
        "bad-chapter",
        "bad-default",
    ],
)
def test_invalid_registry(repo: Path, case: str) -> None:
    roster = repo / "config/set_tools.tsv"
    if case == "unknown":
        _add(repo, "set_tools", "qpda\tghost\tmember\t")
    elif case == "archived":
        (repo / "tools/archived").mkdir()
        (repo / "tools/alpha.yaml").rename(repo / "tools/archived/alpha.yaml")
    elif case == "orphan":
        replace_in(roster, "qpda\talpha\tmember\t\n", "")
    elif case == "empty":
        _add(repo, "sets", "empty\tEmpty\tNobody?\t0")
    elif case == "no-chapter":
        _overlap(repo)
        replace_in(repo / "tools/alpha.yaml", "[general, qp]", "[general]")
    elif case == "no-default":
        replace_in(repo / "config/sets.tsv", "\t1\n", "\t0\n")
    elif case == "bad-role":
        replace_in(roster, "member", "guest")
    else:
        table, row = {
            "all": ("sets", "all\tReserved\tWhy?\t0"),
            "duplicate": ("set_tools", "qpda\talpha\tmember\t"),
            "bad-chapter": ("set_chapters", "qpda\tmissing"),
            "bad-default": ("sets", "second\tSecond\tAnother question?\t1"),
        }[case]
        _add(repo, table, row)
    with pytest.raises(QpdaError):
        load_registry(repo)


def test_unknown_selection(repo: Path) -> None:
    with pytest.raises(QpdaError, match="unknown comparison set"):
        load_registry(repo).select("missing")


@pytest.mark.usefixtures("verified")
@pytest.mark.parametrize("change", ["pin", "template", "identity", "session", "missing"])
def test_synced_evidence_is_reused_then_rejected_in_both_sets(repo: Path, change: str) -> None:
    _overlap(repo)
    shutil.rmtree(repo / "clones")
    (repo / ALPHA_RUN.parent / "notes.txt").touch()
    data: dict[str, Any] = json.loads(json.dumps(export_data(repo)))
    assert len(data["reviews"]) == 3
    assert not data["issues"]
    assert [
        s["votes"]
        for s in data["scores"]
        if s["tool"] == "alpha" and s["chapter"] is None and s["model"] == CODEX_RUN.name
    ] == [4, 4]
    config: dict[str, Any] = {
        "tools": ["alpha"],
        "models": [
            {"harness": "codex", "model": "gpt-6.2-sol"},
            {"harness": "claude-code", "model": "claude-opus-4-1"},
        ],
        "harnesses": ["claude-code"],
        "adversary": True,
    }
    assert len(adversary_targets(repo, config)) == 1
    folder = repo / CODEX_RUN
    if change == "pin":
        replace_in(repo / "tools/alpha.yaml", "v1.2.0", "v1.2.1")
    elif change == "template":
        replace_in(repo / "skills/legacy/qpda-review/review.md", "Review one run", "Assess one run")
    elif change == "identity":
        replace_in(folder / "run.json", "gpt-6.2-sol", "other")
    elif change == "session":
        replace_in(folder / "session.jsonl", "Review one run", "Assess one run")
    else:
        (folder / "run.json").unlink()
    data = json.loads(json.dumps(export_data(repo)))
    assert any(issue["path"] == str(CODEX_RUN) for issue in data["issues"])
    assert not any(s["model"] == CODEX_RUN.name for s in data["scores"])
    assert not adversary_targets(repo, config)
    assert not any(
        str(CODEX_RUN) in t for t in review_targets(repo, {**config, "harnesses": "all"})
    )
    assert (folder / "report.md").is_file()
    for group in data["sets"]:
        row = next(
            c
            for c in group["coverage"]
            if c["tool"] == "alpha" and c["chapter"] is None and c["model"] == CODEX_RUN.name
        )
        assert row["completed"] == 0
        assert row["expected"] == (3 if group["is_default"] else 2)


@pytest.mark.usefixtures("verified")
def test_empty_directories_are_pending_and_partial_records_are_protected(repo: Path) -> None:
    config: dict[str, Any] = {
        "tools": ["alpha"],
        "adversary": True,
        "models": [
            {"harness": "codex", "model": "gpt-6.2-sol"},
            {"harness": "claude-code", "model": "claude-opus-4-1"},
        ],
    }
    primary = repo / "reviews/alpha/general" / CODEX_RUN.name
    check = repo / CODEX_RUN / "adversary" / ALPHA_RUN.name
    primary.mkdir(parents=True)
    check.mkdir(parents=True)
    assert not load_comparison(repo).issues
    report = (primary / "report.md").relative_to(repo).as_posix()
    checked = (check / "adversary.md").relative_to(repo).as_posix()
    assert report in review_targets(repo, config)
    assert checked in adversary_targets(repo, config)
    (primary / "session.jsonl").touch()
    (check / "session.jsonl").touch()
    assert len(load_comparison(repo).issues) == 2
    assert report not in review_targets(repo, config)
    assert checked not in adversary_targets(repo, config)


@pytest.mark.usefixtures("verified")
def test_changed_report_invalidates_only_its_check(repo: Path) -> None:
    with (repo / ALPHA_RUN / "report.md").open("a", encoding="utf-8") as out:
        out.write("\nLater edits.\n")
    comparison = load_comparison(repo)
    assert len(comparison.runs) == 3
    assert not comparison.runs[0].adversaries
    assert len(comparison.issues) == 1
    assert "adversary" in comparison.issues[0].path
