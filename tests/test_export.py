"""Tests for the JSON export the viewer reads."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

import jsonschema
import pytest

from qpda_partlist_review.export import EXPORT_FILE, export_data, write_export
from support import (
    ALPHA_ADVERSARY_RUN,
    ALPHA_RUN,
    CODEX_RUN,
    MEDIAN_ROW,
    REPO_ROOT,
    median_row,
    replace_in,
)

pytestmark = pytest.mark.usefixtures("verified")

if TYPE_CHECKING:
    from pathlib import Path

SCHEMA = REPO_ROOT / "schema" / "qpdac.schema.json"

NOW = datetime(2026, 12, 10, 17, 0, tzinfo=UTC)


def _export(repo: Path) -> dict[str, Any]:
    return json.loads(json.dumps(export_data(repo, now=NOW), ensure_ascii=False))


def _score(
    data: dict[str, Any],
    model: str | None,
    tool: str,
    chapter: str | None,
    section: str | None = None,
) -> dict[str, Any]:
    (score,) = [
        s
        for s in data["scores"]
        if (s["model"], s["tool"], s["chapter"], s["section"]) == (model, tool, chapter, section)
    ]
    return score


def test_export_matches_the_schema(repo: Path) -> None:
    replace_in(
        repo / "config/features.tsv", MEDIAN_ROW, median_row("unsafe", "Breaks the test.", "10.1/x")
    )
    data = _export(repo)
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    jsonschema.validate(export_data(repo, now=NOW), schema, cls=jsonschema.Draft202012Validator)
    assert data["build"] == {"commit": None, "dirty": None, "generated": "2026-12-10T17:00:00Z"}
    raw = next(s for s in data["standards"] if s["code"] == "QP1.2")
    assert (raw["section"], raw["location"]) == ("QP1", "config/standards/qp.md#L13")
    assert [(c["id"], c["source"], c["sections"]) for c in data["chapters"]] == [
        ("general", "rOpenSci", ["G1"]),
        ("qp", "QPDA", ["QP1", "QP2"]),
    ]
    assert [(r["id"], r["chapter"], r["sections"]) for r in data["runs"]] == [
        ("general", "general", ["G1"]),
        ("normalisation", "qp", ["QP1"]),
        ("ui", "qp", ["QP2"]),
    ]
    normalisation = data["sections"][1]
    assert normalisation["standards"] == ["QP1.0", "QP1.1", "QP1.2", "QP1.3"]
    choice, median = normalisation["features"]
    assert (choice["class"], choice["caution"], choice["references"]) == ("standard", None, [])
    assert (median["class"], median["caution"], median["references"]) == (
        "unsafe",
        "Breaks the test.",
        ["10.1/x"],
    )


def test_scores_count_y_verdicts_per_model_tool_and_chapter(repo: Path) -> None:
    data = _export(repo)
    assert _score(data, None, "alpha", "qp") == {
        "set_id": "qpda",
        "model": None,
        "tool": "alpha",
        "chapter": "qp",
        "section": None,
        "ticks": 5,
        "votes": 8,
        "counts": {"Y": 5, "N": 1, "NA": 2},
        "percent": 63,
        "level": 3,
    }
    alpha_claude = _score(data, "claude-code-claude-opus-4-1", "alpha", None)
    assert (alpha_claude["ticks"], alpha_claude["votes"]) == (2, 4)
    assert (alpha_claude["percent"], alpha_claude["level"]) == (50, 2)
    assert _score(data, None, "beta", None)["percent"] == 25


def test_runs_carry_verdicts_features_and_adversary_findings(repo: Path) -> None:
    data = _export(repo)
    (run,) = [r for r in data["reviews"] if r["report"] == f"{ALPHA_RUN.as_posix()}/report.md"]
    assert run["run"] == "normalisation"
    disputed = {v["standard"]: v["disputed"] for v in run["verdicts"]}
    assert disputed == {"QP1.0": False, "QP1.1": False, "QP1.2": True, "QP1.3": False}
    features = {f["label"]: f for f in run["features"]}
    assert features["median centring"]["name"] == "normalise"
    assert features["robust z-score"]["proposed"] is True
    assert features["robust z-score"]["false_claim"] is True
    (adversary,) = run["adversaries"]
    assert adversary["report"] == f"{ALPHA_ADVERSARY_RUN.as_posix()}/adversary.md"
    assert adversary["findings"][0] == "1 of 4 verdicts disputed"


def test_defects_carry_the_standard_they_break(repo: Path) -> None:
    (run,) = [
        r for r in _export(repo)["reviews"] if r["report"] == f"{CODEX_RUN.as_posix()}/report.md"
    ]
    assert [defect["standard"] for defect in run["defects"]] == ["QP1.0", None]


def test_models_are_listed_once_in_label_order(repo: Path) -> None:
    labels = [model["label"] for model in _export(repo)["models"]]
    assert labels == sorted(set(labels))
    assert "codex-gpt-6-2-sol" in labels


def test_excluded_sections_stay_in_the_reviews_but_leave_the_scores(repo: Path) -> None:
    replace_in(repo / "tools/alpha.yaml", "papers:", "excluded_sections: [QP1]\npapers:")
    data = _export(repo)
    alpha = next(tool for tool in data["tools"] if tool["id"] == "alpha")
    assert (alpha["chapters"], alpha["excluded_sections"]) == (["general", "qp"], ["QP1"])
    assert len([r for r in data["reviews"] if r["tool"] == "alpha"]) == 2
    assert [s for s in data["scores"] if s["tool"] == "alpha"] == []
    assert _score(data, None, "beta", "qp")["votes"] == 4


def test_archived_tools_and_chapters_a_tool_leaves_out_are_dropped(repo: Path) -> None:
    replace_in(repo / "tools/alpha.yaml", "chapters: [general, qp]", "chapters: [general]")
    archived = repo / "tools/archived"
    archived.mkdir()
    (repo / "tools/beta.yaml").rename(archived / "beta.yaml")
    replace_in(repo / "config/set_tools.tsv", "qpda\tbeta\tmember\t\n", "")
    data = _export(repo)
    assert [tool["id"] for tool in data["tools"]] == ["alpha"]
    assert data["reviews"] == []
    assert data["scores"] == []


def test_tools_carry_the_profile_of_each_measured_component(repo: Path) -> None:
    history = {"first_commit": "2020-01-02", "last_commit": "2026-11-30", "commits": 120}
    stats = {
        "revision": "a1b2c3d",
        "first_revision": "0f1e2d3",
        "last_revision": "a1b2c3d",
        "first_ai_date": "2025-03-04",
        "first_ai_revision": "9a8b7c6",
        "ai_commits": 7,
        "source_lines": 5400,
        "ci_paths": [".github/workflows/check.yaml", ".github/workflows/site.yaml"],
        "coverage_configured": True,
        "coverage_percent": 81.5,
        "coverage_source": "codecov",
    }
    profile = {
        "schema": 1,
        "tool": "alpha",
        "measured_on": "2026-12-01",
        "components": [
            {
                "name": "alphalib",
                "repository": "https://example.org/alpha/alphalib",
                "version": "v1.2.0",
                **history,
                "contributors": 4,
                "tags": 9,
                "stats": stats,
                "source": "git log v1.2.0",
            },
            {
                "name": "alphaapp",
                "repository": "https://example.org/alpha/alphaapp",
                "version": "0123456789abcdef0123456789abcdef01234567",
                **history,
                "contributors": 1,
                "tags": 0,
                "stats": None,
                "source": "git log",
            },
        ],
        "papers": [{"doi": "10.1234/alpha.2024.1", "cited_by_count": 42, "source": "openalex"}],
    }
    (repo / "tools/alpha.profile.json").write_text(json.dumps(profile), encoding="utf-8")
    data = _export(repo)
    jsonschema.validate(
        data, json.loads(SCHEMA.read_text(encoding="utf-8")), cls=jsonschema.Draft202012Validator
    )
    alpha = next(tool for tool in data["tools"] if tool["id"] == "alpha")
    assert alpha["profiled_on"] == "2026-12-01"
    assert alpha["papers"] == [{"doi": "10.1234/alpha.2024.1", "cited_by": 42}]
    library, app = (component["profile"] for component in alpha["components"])
    assert library == {
        **history,
        "contributors": 4,
        "tags": 9,
        "stats": {
            **{key: value for key, value in stats.items() if key != "ci_paths"},
            "ci_configs": 2,
        },
    }
    assert app == {**history, "contributors": 1, "tags": 0, "stats": None}


def test_a_review_without_its_prompt_is_preserved_and_excluded(repo: Path) -> None:
    (repo / CODEX_RUN / "prompt.md").unlink()
    data = _export(repo)
    assert len(data["reviews"]) == 2
    assert "prompt.md: not found" in data["issues"][0]["reason"]


def test_tools_carry_their_yaml_source(repo: Path) -> None:
    data = _export(repo)
    alpha = next(tool for tool in data["tools"] if tool["id"] == "alpha")
    assert alpha["yaml"] == (repo / "tools/alpha.yaml").read_text(encoding="utf-8")


def test_tables_hold_the_config_files_cell_by_cell(repo: Path) -> None:
    tables = {table["id"]: table for table in _export(repo)["tables"]}
    assert list(tables) == [
        "chapters",
        "sections",
        "standards",
        "runs",
        "run_sections",
        "features",
        "feature_terms",
        "sets",
        "set_tools",
        "set_chapters",
        "set_features",
    ]
    standards = tables["standards"]
    assert standards["path"] == "config/standards.tsv"
    lines = (repo / standards["path"]).read_text(encoding="utf-8").splitlines()
    assert standards["columns"] == lines[0].split("\t")
    assert standards["rows"] == [line.split("\t") for line in lines[1:]]
    assert tables["feature_terms"]["rows"] == []


def test_write_export_creates_the_folder(repo: Path, tmp_path: Path) -> None:
    path = write_export(repo, tmp_path / "site" / "data")
    assert path == tmp_path / "site" / "data" / EXPORT_FILE
    assert json.loads(path.read_text(encoding="utf-8"))["format"] == 11


def test_chapters_carry_their_document(repo: Path) -> None:
    chapters = {chapter["id"]: chapter for chapter in _export(repo)["chapters"]}
    assert chapters["qp"]["text"] == (repo / "config/standards/qp.md").read_text(encoding="utf-8")


def test_section_scores_add_up_to_the_chapter_score(repo: Path) -> None:
    data = _export(repo)
    sections = [
        s for s in data["scores"] if (s["model"], s["tool"], s["chapter"]) == (None, "alpha", "qp")
    ]
    by_section = [s for s in sections if s["section"] is not None]
    assert {s["section"] for s in by_section} <= {"QP1", "QP2"}
    assert sum(s["votes"] for s in by_section) == _score(data, None, "alpha", "qp")["votes"]
    assert (
        _score(data, None, "alpha", "qp", "QP1")["ticks"]
        <= _score(data, None, "alpha", "qp")["ticks"]
    )


def test_reviews_carry_their_task_and_the_prompt_text_they_were_sent(repo: Path) -> None:
    data = _export(repo)
    assert [prompt["id"] for prompt in data["prompts"]] == ["normalisation-1"]
    assert data["prompts"][0]["text"].startswith("# Rules")
    for review in data["reviews"]:
        recorded = (repo / review["report"]).with_name("prompt.md").read_text(encoding="utf-8")
        assert f"{review['task']}\n\n{data['prompts'][0]['text']}" == recorded
        assert review["prompt"] == "normalisation-1"
    assert "Tool: beta" in next(r["task"] for r in data["reviews"] if r["tool"] == "beta")


def test_a_superseded_prompt_is_excluded(repo: Path) -> None:
    replace_in(repo / CODEX_RUN / "prompt.md", "# Rules", "# Revised rules")
    data = _export(repo)
    assert [prompt["id"] for prompt in data["prompts"]] == ["normalisation-1"]
    assert data["issues"][0]["path"] == str(CODEX_RUN)
    assert all(r["report"] != f"{CODEX_RUN}/report.md" for r in data["reviews"])
