"""Tests for the qpda command line."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

from qpda_partlist_review import cli
from qpda_partlist_review.cli import main
from support import ALPHA_RUN, BETA_RUN, CODEX_RUN, replace_in


def test_help_lists_every_command(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as raised:
        main(["--help"])
    assert raised.value.code == 0
    out = capsys.readouterr().out
    for command in (
        "grid",
        "render-prompt",
        "run",
        "check-prompt",
        "redact",
        "profile",
        "export",
        "site",
        "publish",
        "view",
        "sync",
    ):
        assert command in out


def test_render_prompt(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--root", str(repo), "render-prompt", "alpha", "normalisation"]) == 0
    assert capsys.readouterr().out.startswith("# Task\n\nReview one run of one tool")
    report = str(repo / ALPHA_RUN / "report.md")
    command = ["render-prompt", "--kind", "adversary", "--report", report, "alpha", "normalisation"]
    assert main(["--root", str(repo), *command]) == 0
    assert capsys.readouterr().out.startswith("# Task\n\nCheck one review report")


def test_prompts_are_written_for_every_tool_and_run(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["--root", str(repo), "prompts"]) == 0
    assert capsys.readouterr().out.splitlines()[0] == "build/prompts/alpha/general.md"
    assert (repo / "build/prompts/beta/ui.md").is_file()


def test_root_is_found_from_the_working_directory(
    repo: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.chdir(repo / "tools")
    assert main(["render-prompt", "beta", "ui"]) == 0
    assert "betapy" in capsys.readouterr().out


def test_check_prompt_exit_status(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--root", str(repo), "check-prompt", str(repo / ALPHA_RUN)]) == 0
    assert capsys.readouterr().out.startswith("passed")
    replace_in(repo / BETA_RUN / "session.jsonl", "Part: normalisation", "Part: ui")
    assert main(["--root", str(repo), "check-prompt", str(repo / BETA_RUN)]) == 1
    assert capsys.readouterr().out.startswith("failed")


def test_errors_exit_with_status_2(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--root", str(repo), "render-prompt", "gamma", "ui"]) == 2
    assert "qpda: error: " in capsys.readouterr().err


def test_dry_run(repo: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    arguments = ["--root", str(repo), "run", "alpha", "normalisation", "--harness", "pi"]
    arguments += ["--model", "anthropic/m", "--workdir-base", str(tmp_path), "--dry-run"]
    assert main(arguments) == 0
    out = capsys.readouterr().out
    assert f"run directory: {tmp_path}/qpda-run-" in out
    assert "command: pi -p --no-context-files" in out
    assert "copied to" not in out


def test_run_reports_the_destination(
    repo: Path,
    tmp_path: Path,
    fake_bin: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setenv("FAKE_REPORT", str(repo / ALPHA_RUN / "report.md"))
    arguments = ["--root", str(repo), "run", "alpha", "normalisation", "--harness", "claude-code"]
    arguments += ["--model", "claude-opus-4-1", "--workdir-base", str(tmp_path)]
    assert main(arguments) == 2
    assert "holds a session" in capsys.readouterr().err
    assert main([*arguments, "--force"]) == 0
    assert f"copied to: {repo / ALPHA_RUN}" in capsys.readouterr().out


def test_codex_run_uses_the_codex_home(
    repo: Path,
    tmp_path: Path,
    fake_bin: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setenv("FAKE_REPORT", str(repo / ALPHA_RUN / "report.md"))
    codex_home = tmp_path / "codex-home"
    arguments = ["--root", str(repo), "run", "alpha", "normalisation", "--harness", "codex"]
    arguments += ["--model", "gpt-6.2-sol", "--codex-home", str(codex_home)]
    assert main([*arguments, "--workdir-base", str(tmp_path), "--force"]) == 0
    out = capsys.readouterr().out
    assert "command: codex exec --ignore-user-config" in out
    assert f"copied to: {repo / CODEX_RUN}" in out
    assert list((codex_home / ".codex" / "sessions").rglob("rollout-*.jsonl"))


def test_redact(repo: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    run_dir = tmp_path / "qpda-run-1"
    target = tmp_path / "notes.txt"
    target.write_text(f"see {run_dir}/src\n", encoding="utf-8")
    assert main(["--root", str(repo), "redact", str(target), "--run-dir", str(run_dir)]) == 0
    assert target.read_text(encoding="utf-8") == "see <run-dir>/src\n"
    assert "1 replacements" in capsys.readouterr().out


def test_profile(
    repo: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def fake_profile(root: Path, tool_id: str) -> Path:
        return root / "tools" / f"{tool_id}.profile.json"

    monkeypatch.setattr(cli, "profile_tool", fake_profile)
    assert main(["--root", str(repo), "profile", "alpha"]) == 0
    assert capsys.readouterr().out.strip().endswith("alpha.profile.json")


def test_export(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--root", str(repo), "export"]) == 0
    path = repo / "build" / "data" / "qpdac.json"
    assert capsys.readouterr().out.strip() == str(path)
    assert path.is_file()


def test_publish_writes_viewer_export_and_guides(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _guides(repo)
    snapshots = repo / "build" / "snapshots"
    snapshots.mkdir(parents=True)
    for name in ("qpdac-reviews-2026-12-11.zip", "qpdac-reviews-2026-12-20.zip", "notes.txt"):
        (snapshots / name).write_bytes(b"zip")
    assert main(["--root", str(repo), "publish"]) == 0
    site = repo / "build" / "site"
    assert capsys.readouterr().out.strip() == str(site)
    assert "<qpdac-app>" in (site / "index.html").read_text(encoding="utf-8")
    assert (site / "data" / "qpdac.json").is_file()
    assert (site / "docs" / "index.html").read_text(encoding="utf-8") == "<html>guides</html>"
    assert sorted(path.name for path in (site / "rounds").iterdir()) == [
        "index.html",
        "qpdac-reviews-2026-12-11.zip",
        "qpdac-reviews-2026-12-20.zip",
    ]
    index = (site / "rounds" / "index.html").read_text(encoding="utf-8")
    newer = index.index('href="qpdac-reviews-2026-12-20.zip"')
    assert newer < index.index('href="qpdac-reviews-2026-12-11.zip"')


def test_publish_without_rounds_says_so(repo: Path) -> None:
    _guides(repo)
    assert main(["--root", str(repo), "publish"]) == 0
    index = repo / "build" / "site" / "rounds" / "index.html"
    assert "No review round archived yet." in index.read_text(encoding="utf-8")


def _guides(repo: Path) -> None:
    """Stand in for the Zensical build of the guides."""
    guides = repo / "docs" / "site"
    guides.mkdir(parents=True)
    (guides / "index.html").write_text("<html>guides</html>", encoding="utf-8")


def test_publish_needs_the_guides_and_an_empty_folder(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["--root", str(repo), "publish"]) == 2
    assert "run qpda site, then the Zensical build" in capsys.readouterr().err
    (repo / "full").mkdir()
    (repo / "full" / "file").write_text("x", encoding="utf-8")
    assert main(["--root", str(repo), "publish", "full"]) == 2
    assert "publish into an empty folder" in capsys.readouterr().err


def test_site(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--root", str(repo), "site"]) == 0
    site_source = repo / "docs" / "site-src"
    assert capsys.readouterr().out.strip() == str(site_source)
    assert (site_source / "index.md").is_file()


def test_deploy_prints_the_commands(
    repo: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def fake_deploy(root: Path, target: str | None) -> list[list[str]]:
        return [["rsync", str(target)]]

    monkeypatch.setattr(cli, "deploy", fake_deploy)
    assert main(["--root", str(repo), "deploy", "--target", "u@h:/a/b/c/"]) == 0
    assert capsys.readouterr().out.strip() == "rsync u@h:/a/b/c/"


def test_deploy_without_a_target_is_an_error(
    repo: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv("QPDA_DEPLOY_TARGET", raising=False)
    assert main(["--root", str(repo), "deploy"]) == 2
    assert "no deploy target; set QPDA_DEPLOY_TARGET" in capsys.readouterr().err


def test_sync_and_check(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--root", str(repo), "sync", "--check"]) == 1
    assert "differs: skills/qpda-review/references/runs.md" in capsys.readouterr().out
    assert main(["--root", str(repo), "sync"]) == 0
    assert "updated: skills/qpda-review/references/runs.md" in capsys.readouterr().out
    assert main(["--root", str(repo), "sync", "--check"]) == 0


@pytest.mark.parametrize(
    ("arguments", "options"),
    [
        (["all", "--dry-run"], ["-j", "1", "--dry-run"]),
        (["review"], ["--until", "review", "-j", "6"]),
        (["adversary"], ["--until", "adversary", "-j", "6"]),
        (["profile"], ["--until", "profile", "-j", "1"]),
    ],
)
def test_grid_runs_the_requested_stage(
    repo: Path, monkeypatch: pytest.MonkeyPatch, arguments: list[str], options: list[str]
) -> None:
    monkeypatch.delenv("HARNESSES", raising=False)

    def fake_run(
        command: list[str], *, cwd: Path, check: bool
    ) -> subprocess.CompletedProcess[bytes]:
        assert cwd == repo
        assert not check
        assert command == [
            sys.executable,
            "-m",
            "snakemake",
            "-s",
            "workflow.smk",
            "all",
            "--keep-going",
            *options,
            "--resources",
            "qwen=2",
            "deepseek=2",
            "codex=2",
        ]
        return subprocess.CompletedProcess(command, 1)

    monkeypatch.setattr(cli, "run_process", fake_run)
    assert main(["--root", str(repo), "grid", *arguments]) == 1


@pytest.mark.parametrize("harnesses", ["[pi]", "[codex, claude-code]"])
def test_grid_limits_jobs_to_this_machine(
    repo: Path, monkeypatch: pytest.MonkeyPatch, harnesses: str
) -> None:
    def fake_run(
        command: list[str], *, cwd: Path, check: bool
    ) -> subprocess.CompletedProcess[bytes]:
        assert "--dry-run" in command
        assert command[-2:] == ["--config", f"harnesses={harnesses}"]
        return subprocess.CompletedProcess(command, 0)

    monkeypatch.setenv("HARNESSES", harnesses)
    monkeypatch.setattr(cli, "run_process", fake_run)
    assert main(["--root", str(repo), "grid", "all", "--dry-run"]) == 0
