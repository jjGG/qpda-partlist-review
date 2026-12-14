"""End-to-end checks for the Gemini command and its private review directory."""

from __future__ import annotations

import json
import subprocess
from typing import TYPE_CHECKING
from zipfile import ZipFile

import pytest

from qpda_partlist_review import gemini
from qpda_partlist_review.cli import main
from support import ALPHA_RUN, REPO_ROOT, make_executable, replace_in

if TYPE_CHECKING:
    from pathlib import Path


@pytest.fixture
def comparison(repo: Path, fake_bin: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """One job with both components, a complete synthetic report and a fake agy on PATH."""
    for table, row in (
        ("sets", "data_import\tImport\tImport?\t0"),
        ("set_chapters", "data_import\tgeneral"),
        ("set_tools", "data_import\talpha\tmember\t"),
    ):
        with (repo / f"config/{table}.tsv").open("a", encoding="utf-8") as stream:
            stream.write(row + "\n")
    original = (repo / ALPHA_RUN / "report.md").read_text(encoding="utf-8")
    header = original.split("  harness:")[0].replace("run: normalisation", "run: general")
    report = (
        header
        + """  harness: Antigravity CLI
  model: gemini-test
  skill: qpda-review
  verdicts:
    - {standard: G1.0, verdict: "Y", reason: "Cited."}
    - {standard: G1.3, verdict: "N", reason: "No glossary."}
---
"""
    )
    (repo / "example.md").write_text(report, encoding="utf-8")
    monkeypatch.setenv("EXAMPLE", str(repo / "example.md"))
    monkeypatch.setenv("MODE", "normal")

    def choose(prompt: str) -> str:
        assert "Gemini model ID" in prompt
        return "gemini-test"

    monkeypatch.setattr("builtins.input", choose)
    make_executable(
        fake_bin.parent / "bin",
        "agy",
        r"""set -eu
case "$1" in
  --version) echo 'agy 1.2.3'; exit 0 ;;
  models) echo 'gemini-test'; exit 0 ;;
esac
test "$1" = --model && test "$2" = gemini-test || exit 3
test "$3" = -p && test "$5" = --output-format && test "$6" = stream-json || exit 4
test -d src/alphalib && test -d src/alphaapp || exit 5
printf '%s' "$4" > "$EXAMPLE.prompt"
echo '{"event":"init","init":{"model":"gemini-test"}}'
echo '{"event":"step_update","step_update":{"text_delta":"private session"}}'
echo '{"event":"result","result":{"status":"SUCCESS"}}'
case "$MODE" in
    stop) exit 6 ;;
    missing) exit 0 ;;
    symlink) ln -s "$EXAMPLE" report.md ;;
    bad-stream) echo 'malformed' ;;
    wrong-model) echo '{"event":"init","init":{"model":"other"}}' ;;
    limit) echo '{"event":"result","result":{"status":"ERROR"}}' ;;
    *) cp "$EXAMPLE" report.md ;;
esac""",
    )
    return repo


def invoke(root: Path, *options: str) -> int:
    return main(["--root", str(root), "gemini", "--set", "data_import", *options])


@pytest.mark.parametrize(
    ("name", "summary"),
    [("qpda", "66 reviews on 8 tools"), ("data_import", "15 reviews on 5 tools")],
)
def test_preview(name: str, summary: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--root", str(REPO_ROOT), "gemini", "--set", name, "--dry-run"]) == 0
    assert capsys.readouterr().out.strip().endswith(summary)


def test_round_and_resume(comparison: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    root = comparison
    assert invoke(root) == 0
    folder = root.parent / "gemini-data_import"
    dest = folder / "alpha/general"
    prompt = (root / "example.md.prompt").read_text(encoding="utf-8")
    assert "# Required standard IDs" in prompt
    assert (dest / "prompt.md").read_text(encoding="utf-8") == prompt
    info = json.loads((dest / "metadata.json").read_text(encoding="utf-8"))
    assert info["model"] == "gemini-test"
    assert info["version"] == "1.2.3"
    assert len(list(dest.glob("attempt-*/session.jsonl"))) == 1
    with ZipFile(folder.with_suffix(".zip")) as archive:
        assert sorted(archive.namelist()) == [
            "alpha/general/metadata.json",
            "alpha/general/prompt.md",
            "alpha/general/report.md",
        ]
    monkeypatch.setenv("MODE", "stop")
    assert invoke(root) == 0
    assert invoke(root, "--model", "gemini-test") == 0
    assert invoke(root, "--model", "gemini-other") == 2
    replace_in(dest / "prompt.md", "Task", "Changed")
    assert invoke(root) == 2


@pytest.mark.parametrize(
    ("mode", "message"),
    [
        ("missing", "regular report"),
        ("symlink", "regular report"),
        ("stop", "exited 6"),
        ("wrong-model", "did not confirm"),
        ("limit", "did not confirm"),
        ("bad-stream", "Gemini round stopped"),
    ],
)
def test_unsuccessful_session(
    comparison: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    mode: str,
    message: str,
) -> None:
    monkeypatch.setenv("MODE", mode)
    assert invoke(comparison, "--model", "gemini-test") == 2
    assert message in capsys.readouterr().err
    assert not (comparison.parent / "gemini-data_import.zip").exists()


def test_reject_invalid_model(comparison: Path) -> None:
    assert invoke(comparison, "--model", "other") == 2


def test_timeout(
    comparison: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    replace_in(comparison / "config/gemini.yaml", "timeout_min: 45", "timeout_min: 7")

    def timeout(work: Path, log: Path, model: str, prompt: str, timeout_min: int) -> None:
        assert timeout_min == 7
        program = "agy"
        raise subprocess.TimeoutExpired(program, timeout_min * 60)

    monkeypatch.setattr(gemini, "_execute", timeout)
    assert invoke(comparison) == 2
    assert "after 7 minutes" in capsys.readouterr().err


def test_configured_model_runs_without_asking(
    comparison: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    config = comparison / "config/gemini.yaml"
    config.write_text("model: gemini-test\ntimeout_min: 12\n", encoding="utf-8")
    monkeypatch.delattr("builtins.input")
    assert invoke(comparison, "--dry-run") == 0
    assert "config/gemini.yaml | model: gemini-test | timeout: 12 min" in capsys.readouterr().out
    folder = comparison.parent / "gemini-data_import"
    assert not folder.exists()
    assert invoke(comparison) == 0
    info = json.loads((folder / "alpha/general/metadata.json").read_text(encoding="utf-8"))
    assert (info["model"], info["timeout_min"]) == ("gemini-test", 12)
    replace_in(config, "gemini-test", "gemini-other")
    assert invoke(comparison) == 0
    assert invoke(comparison, "--out", str(folder.parent / "new"), "--model", "gemini-test") == 0


@pytest.mark.parametrize(
    ("yaml", "error"),
    [
        ("model: ask\ntimeout_min: 0", "timeout_min must be positive"),
        ("model: ask\ntimeout_min: true", "expected an integer"),
        ("model: unrelated\ntimeout_min: 5", "Gemini model ID"),
        ("model: ask\ntimeout_mins: 10", "unknown settings"),
    ],
)
def test_invalid_settings_in_preview(
    comparison: Path, capsys: pytest.CaptureFixture[str], yaml: str, error: str
) -> None:
    (comparison / "config/gemini.yaml").write_text(yaml, encoding="utf-8")
    assert invoke(comparison, "--dry-run") == 2
    message = capsys.readouterr().err
    assert "config/gemini.yaml" in message
    assert error in message


@pytest.mark.parametrize(("old", "new"), [("tool: alpha", "tool: beta"), ("G1.3", "G1.0")])
def test_retry_invalid_report(
    comparison: Path, tmp_path: Path, old: str, new: str, capsys: pytest.CaptureFixture[str]
) -> None:
    report = comparison / "example.md"
    original = report.read_text(encoding="utf-8")
    replace_in(report, old, new)
    out = tmp_path / "chosen"
    assert invoke(comparison, "--out", str(out)) == 2
    assert "0/1 passed" in capsys.readouterr().err
    assert not out.with_suffix(".zip").exists()
    report.write_text(original, encoding="utf-8")
    assert invoke(comparison, "--out", str(out)) == 0
    assert out.with_suffix(".zip").exists()
