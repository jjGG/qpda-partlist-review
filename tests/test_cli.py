"""Tests for the qpda command line."""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from zipfile import ZipFile

import pytest

from qpda_partlist_review import cli
from qpda_partlist_review.bundle import build_viewer
from qpda_partlist_review.cli import main
from qpda_partlist_review.deploy import install_viewer, seed_results
from support import ALPHA_RUN, BETA_RUN, CODEX_RUN, REPO_ROOT, replace_in


def test_help_lists_every_command(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--help"]) == 0
    out = capsys.readouterr().out
    assert "Usage: qpdac " in out
    for command in (
        "render-prompt",
        "clone",
        "prompts",
        "grid",
        "gemini",
        "prepare-round",
        "sync-round",
        "run",
        "check-draft",
        "check-prompt",
        "snapshot",
        "redact",
        "profile",
        "export",
        "site",
        "build-site",
        "publish",
        "view",
        "build-viewer",
        "install-viewer",
        "seed-results",
        "publish-result",
        "import-history",
        "sync",
        "--root",
    ):
        assert command in out


def test_command_help_runs_outside_the_checkout(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.chdir(tmp_path)
    assert main(["run", "--help"]) == 0
    out = capsys.readouterr().out
    for option in ("--harness", "--model", "--force", "--dry-run"):
        assert option in out


def test_missing_command_is_a_usage_error(capsys: pytest.CaptureFixture[str]) -> None:
    assert main([]) == 2
    assert "a command is required" in capsys.readouterr().err


@pytest.mark.parametrize(
    ("arguments", "message"),
    [
        (["run", "alpha", "ui", "--harness", "unknown", "--model", "m"], "--harness"),
        (["redact", "--run-dir", "unused"], "PATHS"),
        (["grid", "invalid"], "invalid"),
    ],
)
def test_invalid_arguments_are_usage_errors(
    arguments: list[str], message: str, capsys: pytest.CaptureFixture[str]
) -> None:
    with pytest.raises(SystemExit) as raised:
        main(arguments)
    assert raised.value.code == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert message in captured.err


def test_render_prompt(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--root", str(repo), "render-prompt", "alpha", "normalisation"]) == 0
    assert capsys.readouterr().out.startswith("# Task\n\nReview one run of one tool")
    report = str(repo / ALPHA_RUN / "report.md")
    command = ["render-prompt", "--kind", "adversary", "--report", report, "alpha", "normalisation"]
    assert main(["--root", str(repo), *command]) == 0
    assert capsys.readouterr().out.startswith("# Task\n\nCheck one review report")


def test_clone_reports_every_component_of_the_named_or_all_tools(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    beta = (
        "beta/betapy: https://example.org/beta/betapy at 2.0, "
        "b2c3d4e5f60718293a4b5c6d7e8f901234567890"
    )
    assert main(["--root", str(repo), "clone", "beta"]) == 0
    assert capsys.readouterr().out.splitlines() == [beta]
    assert main(["--root", str(repo), "clone"]) == 0
    assert capsys.readouterr().out.splitlines() == [
        "alpha/alphalib: https://example.org/alpha/alphalib at v1.2.0, "
        "a1b2c3d4e5f60718293a4b5c6d7e8f9012345678",
        "alpha/alphaapp: https://example.org/alpha/alphaapp at "
        "0123456789abcdef0123456789abcdef01234567, 0123456789abcdef0123456789abcdef01234567",
        beta,
    ]


def test_bulk_selection_limits_tools_runs_and_components(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    with (repo / "config/sets.tsv").open("a", encoding="utf-8") as table:
        table.write("docs\tDocs\tDocs?\t0\n")
    with (repo / "config/set_chapters.tsv").open("a", encoding="utf-8") as table:
        table.write("docs\tgeneral\n")
    with (repo / "config/set_tools.tsv").open("a", encoding="utf-8") as table:
        table.write("docs\talpha\tmember\t\n")
    replace_in(
        repo / "tools/alpha.yaml", "  - name: alphaapp", "  - name: alphaapp\n    sections: [QP1]"
    )
    base = ["--root", str(repo)]
    assert main([*base, "clone", "--set", "docs"]) == 0
    (line,) = capsys.readouterr().out.splitlines()
    assert line.startswith("alpha/alphalib:")
    assert main([*base, "prompts", "--set", "docs"]) == 0
    assert capsys.readouterr().out.splitlines() == ["build/prompts/alpha/general.md"]
    assert main([*base, "clone", "beta", "--set", "docs"]) != 0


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
    assert "qpdac: error: " in capsys.readouterr().err


def test_dry_run(repo: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    arguments = ["--root", str(repo), "run", "alpha", "normalisation", "--harness", "pi"]
    arguments += ["--model", "anthropic/m", "--workdir-base", str(tmp_path), "--dry-run"]
    assert main(arguments) == 0
    out = capsys.readouterr().out
    assert f"run directory: {tmp_path}/qpda-run-" in out
    assert "command: pi -p --no-context-files" in out
    assert "copied to" not in out


@pytest.mark.parametrize(
    ("arguments", "options"),
    [
        (["all", "--dry-run"], ["-j", "1", "--dry-run"]),
        (["review"], ["-j", "6"]),
        (["adversary"], ["-j", "6"]),
        (
            ["feature-adversary", "--tools", "alpha,beta"],
            ["--rerun-incomplete", "--forceall", "-j", "6"],
        ),
        (["profile"], ["-j", "1"]),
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
            "all" if arguments[0] == "all" else f"selected_{arguments[0].replace('-', '_')}",
            "--keep-going",
            *options,
            "--resources",
            "qwen=2",
            "deepseek=2",
            "codex=2",
            *(["--config", 'tools=["alpha", "beta"]'] if "--tools" in arguments else []),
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
        assert command[-3:] == ["--config", f"harnesses={harnesses}", "comparison_set=all"]
        return subprocess.CompletedProcess(command, 0)

    monkeypatch.setenv("HARNESSES", harnesses)
    monkeypatch.setattr(cli, "run_process", fake_run)
    assert main(["--root", str(repo), "grid", "all", "--dry-run", "--set", "all"]) == 0
    assert main(["--root", str(repo), "grid", "review", "--set", "unknown"]) != 0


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


def test_snapshot_prints_the_zip_relative_to_the_root(
    repo: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setenv("PI_CODING_AGENT_DIR", str(tmp_path / "pi-agent"))
    assert main(["--root", str(repo), "snapshot", "--out", "round"]) == 0
    printed = capsys.readouterr().out.strip()
    assert re.fullmatch(r"round/qpdac-reviews-\d{8}T\d{6}Z-[0-9a-f]{16}\.zip", printed)
    assert (repo / printed).is_file()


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
        with ZipFile(snapshots / name, "w") as archive:
            generated = name.removeprefix("qpdac-reviews-").removesuffix(".zip") + "T11:00:00Z"
            archive.writestr("qpdac.json", json.dumps({"build": {"generated": generated}}))
    assert main(["--root", str(repo), "publish"]) == 0
    site = repo / "build" / "site"
    assert capsys.readouterr().out.strip() == str(site)
    assert "<qpdac-app>" in (site / "index.html").read_text(encoding="utf-8")
    assert (site / "data" / "qpdac.json").is_file()
    assert (site / "docs" / "index.html").read_text(encoding="utf-8") == "<html>guides</html>"
    versions = json.loads((site / "rounds/versions.json").read_text())
    assert [v["generated"] for v in versions] == ["2026-12-20T11:00:00Z", "2026-12-11T11:00:00Z"]
    assert [v["release"] for v in versions] == [2, 1]
    assert not (site / "qpdac-site.zip").exists()
    assert not (site / "rounds/notes.txt").exists()
    index = (site / "rounds" / "index.html").read_text(encoding="utf-8")
    newer = index.index('href="qpdac-reviews-2026-12-20.zip"')
    assert newer < index.index('href="qpdac-reviews-2026-12-11.zip"')


def test_backfilling_an_older_archive_preserves_release_numbers(repo: Path) -> None:
    _guides(repo)
    snapshots = repo / "build/snapshots"
    snapshots.mkdir(parents=True)
    for day in ("20", "11"):
        name = f"qpdac-reviews-2026-12-{day}.zip"
        with ZipFile(snapshots / name, "w") as archive:
            generated = f"2026-12-{day}T14:00:00Z"
            archive.writestr("qpdac.json", json.dumps({"build": {"generated": generated}}))
        assert main(["--root", str(repo), "publish", day]) == 0
    first = json.loads((repo / "20/rounds/versions.json").read_text())
    later = json.loads((repo / "11/rounds/versions.json").read_text())
    assert later[1] == first[0]
    assert [entry["release"] for entry in later] == [2, 1]


def _check_version(site: Path) -> str:
    versions = json.loads((site / "rounds/versions.json").read_text())
    assert len(versions) == 1
    entry = versions[0]
    path = site / "rounds" / entry["zip"]
    assert entry["bytes"] == path.stat().st_size
    assert entry["current"] is True
    assert entry["release"] == 1
    assert entry["sha256"] == hashlib.sha256(path.read_bytes()).hexdigest()
    with ZipFile(path) as archive:
        raw = archive.read("qpdac.json")
        assert raw == (site / "data/qpdac.json").read_bytes()
        assert raw == (site / "rounds" / entry["json"]).read_bytes()
        assert len(archive.namelist()) > 2
        assert not any(n.endswith((".html", ".js", ".css")) for n in archive.namelist())
    return str(entry["zip"])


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
    assert "run qpdac site, then the Zensical build" in capsys.readouterr().err
    (repo / "full").mkdir()
    (repo / "full" / "file").write_text("x", encoding="utf-8")
    assert main(["--root", str(repo), "publish", "full"]) == 2
    assert "publish into an empty folder" in capsys.readouterr().err


def test_site(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--root", str(repo), "site"]) == 0
    site_source = repo / "docs" / "site-src"
    assert capsys.readouterr().out.strip() == str(site_source)
    assert (site_source / "index.md").is_file()


@pytest.mark.parametrize("build_status", [0, 1])
def test_build_site_updates_the_site_after_the_guides_build(
    repo: Path, monkeypatch: pytest.MonkeyPatch, build_status: int
) -> None:
    site = repo / "build" / "site"
    site.mkdir(parents=True)
    previous = site / "index.html"
    previous.write_text("old site", encoding="utf-8")

    def fake_run(
        command: list[str], *, cwd: Path, check: bool
    ) -> subprocess.CompletedProcess[bytes]:
        assert command == [sys.executable, "-m", "zensical", "build", "--clean"]
        assert cwd == repo / "docs"
        assert not check
        assert (cwd / "site-src" / "index.md").is_file()
        if build_status == 0:
            _guides(repo)
        return subprocess.CompletedProcess(command, build_status)

    monkeypatch.setattr(cli, "run_process", fake_run)
    assert main(["--root", str(repo), "build-site"]) == build_status
    if build_status == 0:
        assert "<qpdac-app>" in previous.read_text(encoding="utf-8")
        assert (site / "docs" / "index.html").is_file()
    else:
        assert previous.read_text(encoding="utf-8") == "old site"


def test_build_site_creates_the_site_on_the_first_build(
    repo: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def fake_run(
        command: list[str], *, cwd: Path, check: bool
    ) -> subprocess.CompletedProcess[bytes]:
        _guides(repo)
        return subprocess.CompletedProcess(command, 0)

    monkeypatch.setattr(cli, "run_process", fake_run)
    site = repo / "build" / "site"
    assert not site.exists()
    assert main(["--root", str(repo), "build-site"]) == 0
    assert capsys.readouterr().out.splitlines() == [str(repo / "docs" / "site-src"), str(site)]
    assert "<qpdac-app>" in (site / "index.html").read_text(encoding="utf-8")


def test_view_serves_the_site_folder_on_the_port(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    served: list[tuple[Path, int]] = []

    def fake_serve(site: Path, *, port: int) -> None:
        served.append((site, port))

    monkeypatch.setattr(cli, "serve", fake_serve)
    assert main(["--root", str(repo), "view"]) == 0
    assert main(["--root", str(repo), "view", "--site", "elsewhere", "--port", "9000"]) == 0
    assert served == [(repo / "build" / "site", 8102), (repo / "elsewhere", 9000)]


def test_view_routes_multiple_zips_to_the_portable_viewer(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[tuple[tuple[Path, ...], int]] = []

    def capture(archives: tuple[Path, ...], *, port: int) -> None:
        calls.append((archives, port))

    monkeypatch.setattr(cli, "serve_archives", capture)
    assert main(["--root", str(repo), "view", "one.zip", "two.zip", "--port", "8123"]) == 0
    assert calls == [((Path("one.zip"), Path("two.zip")), 8123)]


def test_sync_and_check(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--root", str(repo), "sync", "--check"]) == 1
    assert "differs: skills/qpda-review/references/runs.md" in capsys.readouterr().out
    assert main(["--root", str(repo), "sync"]) == 0
    assert "updated: skills/qpda-review/references/runs.md" in capsys.readouterr().out
    assert main(["--root", str(repo), "sync", "--check"]) == 0


def _gemini(root: Path, *options: str) -> int:
    return main(["--root", str(root), "gemini", "--set", "data_import", *options])


@pytest.mark.parametrize(
    ("name", "summary"),
    [
        ("qpda", "58 reviews on 8 tools"),
        ("data_import", "15 reviews on 5 tools"),
        ("ropensci_stats", "97 reviews on 27 tools"),
    ],
)
def test_gemini_preview(name: str, summary: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--root", str(REPO_ROOT), "gemini", "--set", name, "--dry-run"]) == 0
    assert capsys.readouterr().out.strip().endswith(summary)


@pytest.mark.parametrize("name", ["all", "unknown"])
def test_gemini_requires_one_registered_set(name: str, repo: Path) -> None:
    assert main(["--root", str(repo), "gemini", "--set", name, "--dry-run"]) == 2


def test_gemini_uses_the_grid_and_resumes(
    gemini_repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = gemini_repo
    folder = root.parent / "gemini-data_import"
    dest = folder / "reviews/alpha/general/gemini-gemini-test"
    monkeypatch.setenv("HARNESSES", "[pi]")
    monkeypatch.setenv("MODE", "stop")
    assert _gemini(root) != 0
    assert not folder.with_suffix(".zip").exists()
    assert (
        "agy exited with status 6"
        in (folder / "logs/review/alpha/general/gemini-gemini-test.log").read_text()
    )
    monkeypatch.setenv("MODE", "normal")
    monkeypatch.delattr("builtins.input")
    assert _gemini(root) == 0
    assert (root / ALPHA_RUN / "report.md").is_file()
    assert not (root / "reviews/round.json").exists()
    assert list((folder / ".snakemake/log").glob("*.log"))
    assert (dest / "session.jsonl").is_file()
    assert (dest / "prompt.md").read_text() == (root / "example.md.prompt").read_text()
    with ZipFile(folder.with_suffix(".zip")) as archive:
        assert sorted(archive.namelist()) == [
            f"alpha/general/gemini-gemini-test/{name}"
            for name in ("prompt.md", "report.md", "run.json")
        ]
        assert all(b"private session" not in archive.read(name) for name in archive.namelist())
    monkeypatch.setenv("MODE", "stop")
    replace_in(root / "config/gemini.yaml", "model: ask", "model: gemini-new")
    assert _gemini(root) == 0
    assert _gemini(root, "--model", "gemini-other") == 2
    replace_in(dest / "prompt.md", "Task", "Changed")
    assert _gemini(root, "--model", "gemini-test") == 2


def test_gemini_config_and_timeout(
    gemini_repo: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    config = gemini_repo / "config/gemini.yaml"
    config.write_text("model: gemini-test\ntimeout_min: 12\n", encoding="utf-8")
    monkeypatch.delattr("builtins.input")
    assert _gemini(gemini_repo, "--dry-run") == 0
    assert "config/gemini.yaml | model: gemini-test | timeout: 12 min" in capsys.readouterr().out
    assert not (gemini_repo.parent / "gemini-data_import").exists()

    def inspect_grid(
        command: list[str], *, cwd: Path, check: bool
    ) -> subprocess.CompletedProcess[bytes]:
        assert command[1:6] == ["-m", "snakemake", "-s", "workflow.smk", "selected_review"]
        assert command[command.index("-j") + 1] == "1"
        assert "comparison_set=data_import" in command
        grid = json.loads((cwd / "config/review-grid.yaml").read_text())
        assert grid["models"] == [{"harness": "gemini", "model": "gemini-alternative"}]
        assert grid["timeout_min"] == 12
        assert not grid["adversary"]
        return subprocess.CompletedProcess(command, 1)

    monkeypatch.setattr(cli, "run_process", inspect_grid)
    assert (
        _gemini(
            gemini_repo, "--model", "gemini-alternative", "--out", str(gemini_repo.parent / "new")
        )
        == 1
    )


def test_gemini_requires_compatible_round(gemini_repo: Path, fake_bin: Path) -> None:
    folder = gemini_repo.parent / "gemini-data_import"
    (folder / "reviews").mkdir(parents=True)
    marker = folder / "model.txt"
    marker.write_text("gemini-test")
    assert _gemini(gemini_repo) == 2
    marker.unlink()
    (fake_bin.parent / "bin/agy").write_text("#!/bin/sh\nexit 1\n")
    assert _gemini(gemini_repo) == 2
    assert _gemini(gemini_repo, "--model", "other") == 2
    other = {"harness": "codex", "model": "gpt-test", "primary": True}
    (folder / "reviews/round.json").write_text(json.dumps({"reviewers": [other], "pins": {}}))
    assert _gemini(gemini_repo) == 2


@pytest.mark.parametrize(
    ("yaml", "error"),
    [
        ("model: ask\ntimeout_min: 0", "timeout_min must be positive"),
        ("model: ask\ntimeout_min: true", "expected an integer"),
        ("model: unrelated\ntimeout_min: 5", "Gemini model ID"),
        ("model: ask\ntimeout_mins: 10", "unknown settings"),
    ],
)
def test_invalid_gemini_settings_in_preview(
    gemini_repo: Path, capsys: pytest.CaptureFixture[str], yaml: str, error: str
) -> None:
    (gemini_repo / "config/gemini.yaml").write_text(yaml, encoding="utf-8")
    assert _gemini(gemini_repo, "--dry-run") == 2
    message = capsys.readouterr().err
    assert "config/gemini.yaml" in message
    assert error in message


@pytest.fixture
def separate(repo: Path, verified: None) -> Path:
    """Two sets reuse alpha but hold different reviews in their own rounds."""
    for table, row in (
        ("sets", "second\tSecond\tSecond?\t0"),
        ("set_tools", "second\talpha\tmember\t"),
        ("set_chapters", "second\tqp"),
    ):
        with (repo / f"config/{table}.tsv").open("a", encoding="utf-8") as stream:
            stream.write(row + "\n")
    for name in ("qpda", "second"):
        folder = repo / "output" / name
        shutil.copytree(repo / "reviews", folder / "reviews")
        templates = repo / "prompts" / name
        templates.mkdir()
        for path in (repo / "prompts").glob("*.md"):
            shutil.copy(path, templates)
    shutil.rmtree(repo / "output/second" / ALPHA_RUN)
    shutil.rmtree(repo / "output/second" / BETA_RUN)
    (repo / "docs").mkdir()
    return repo


def test_set_commands_use_distinct_rounds(separate: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    base = ["--root", str(separate)]
    first = separate / "output/qpda"
    second = separate / "output/second"
    replace_in(separate / "prompts/second/review.md", "Review one", "Inspect one")
    assert main([*base, "prompts", "--set", "all"]) == 0
    prompt = "prompts/alpha/normalisation.md"
    assert "Review one" in (first / prompt).read_text()
    assert "Inspect one" in (second / prompt).read_text()
    assert not (second / "prompts/beta").exists()
    assert main([*base, "export", "--set", "all"]) == 2
    assert main([*base, "export", "--set", "second"]) == 0
    assert (second / "data/qpdac.json").exists()
    assert not (first / "data").exists()
    assert main([*base, "prepare-round"]) == 0
    assert main([*base, "prepare-round", "--set", "second"]) == 0

    def sync(work: Path, target: str) -> None:
        assert (work / "reviews").resolve() == second / "reviews"
        assert target == "example:/rounds/second"

    monkeypatch.setattr(cli, "sync_round", sync)
    assert main([*base, "sync-round", "example:/rounds/", "--set", "second"]) == 0
    shutil.rmtree(separate / "prompts/second")
    assert main([*base, "prompts", "--set", "second"]) == 2


def test_grid_uses_independent_workspaces(separate: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[str] = []

    def fake_run(
        command: list[str], *, cwd: Path, check: bool
    ) -> subprocess.CompletedProcess[bytes]:
        name = command[-1].split("=")[1]
        calls.append(name)
        for directory in ("reviews", "logs", ".snakemake"):
            assert (cwd / directory).resolve() == separate / "output" / name / directory
        assert (cwd / "prompts").resolve() == separate / "prompts" / name
        return subprocess.CompletedProcess(command, int(name == "second"))

    monkeypatch.setattr(cli, "run_process", fake_run)
    assert main(["--root", str(separate), "grid", "review", "--set", "all"]) == 1
    assert calls == ["qpda", "second"]


def test_site_retains_other_sets_across_rebuilds(
    separate: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fake_run(
        command: list[str], *, cwd: Path, check: bool
    ) -> subprocess.CompletedProcess[bytes]:
        _guides(cwd.parent)
        return subprocess.CompletedProcess(command, status)

    monkeypatch.setattr(cli, "run_process", fake_run)
    status = 1
    base = ["--root", str(separate), "build-site"]
    assert main(base) == 1
    status = 0
    assert main([*base, "--set", "qpda"]) == 0
    catalog = separate / "build/site/sets/current/catalog.json"
    assert [row["id"] for row in json.loads(catalog.read_bytes())["sets"]] == ["qpda"]
    (separate / "output/qpda/site/data/qpdac.json").unlink()
    assert main([*base, "--set", "second"]) == 2
    assert main(base) == 0
    site = separate / "build/site"
    assert [row["id"] for row in json.loads(catalog.read_bytes())["sets"]] == ["qpda", "second"]
    assert not (site / "qpdac-site.zip").exists()
    first = _check_version(site / "sets/qpda")
    assert main(["--root", str(separate), "snapshot", "--set", "qpda"]) == 0
    history = separate / "output/versions/qpda"
    assert list(history.glob("*.zip")) == [history / first]
    second = _check_version(site / "sets/second")
    assert first != second
    primary = site / "sets/qpda/data/qpdac.json"
    other = site / "sets/second/data/qpdac.json"
    assert len(json.loads(primary.read_text())["reviews"]) == 3
    assert len(json.loads(other.read_text())["reviews"]) == 1
    original = primary.read_bytes()
    shutil.rmtree(separate / "output/second" / CODEX_RUN)
    assert main([*base, "--set", "second"]) == 0
    assert primary.read_bytes() == original
    assert not json.loads(other.read_text())["reviews"]
    assert _check_version(site / "sets/qpda") == first
    assert (site / "sets/second/rounds" / second).is_file()
    (separate / "output/second/reviews/round.json").unlink()
    assert main(base) == 2
    assert primary.read_bytes() == original


def test_viewer_only_reuses_exports_and_imports_old_rounds(separate: Path) -> None:
    args = ["--root", str(separate), "build-site", "--viewer-only"]
    assert main(args) == 2
    assert main(["--root", str(separate), "export", "--set", "qpda"]) == 0
    folder = separate / "output/qpda"
    (folder / "site/docs").mkdir(parents=True)
    shutil.move(folder / "data", folder / "site/data")
    original = (folder / "site/data/qpdac.json").read_bytes()
    snapshots = folder / "snapshots"
    snapshots.mkdir()
    old = snapshots / "qpdac-reviews-2020-01-01.zip"
    with ZipFile(old, "w") as archive:
        archive.writestr("qpdac.json", json.dumps({"build": {"generated": "2020-01-01T09:30:00Z"}}))
    assert main(args) == 2
    assert not (separate / "output/versions").exists()
    migrate = ["--root", str(separate), "import-history"]
    assert main(migrate) == 0
    assert main(migrate) == 0
    assert main(args) == 0
    site = separate / "build/site/sets/qpda"
    history = (site / "rounds/versions.json").read_bytes()
    current, previous = json.loads(history)
    assert (current["release"], previous["release"]) == (2, 1)
    assert current["current"]
    assert not previous["current"]
    assert previous["zip"] == old.name
    assert (site / "rounds" / old.name).read_bytes() == old.read_bytes()
    assert (site / "data/qpdac.json").read_bytes() == original
    # An older deployment had dated files but no release numbers.
    del current["release"], previous["release"]
    (folder / "site/rounds/versions.json").write_text(json.dumps([current, previous]))
    (separate / "output/versions/qpda/releases.txt").unlink()
    shutil.rmtree(folder / "reviews")
    assert main(args) == 2
    assert not (separate / "output/versions/qpda/releases.txt").exists()
    assert main(migrate) == 0
    assert main(args) == 0
    assert (site / "rounds/versions.json").read_bytes() == history
    assert (site / "data/qpdac.json").read_bytes() == original
    assert not (folder / "reviews").exists()


def test_publish_frozen_result(separate: Path, monkeypatch: pytest.MonkeyPatch) -> None:

    def guides(command: list[str], *, cwd: Path, check: bool) -> subprocess.CompletedProcess[bytes]:
        _guides(cwd.parent)
        for md in (cwd / "site-src/reviews").rglob("*.md"):
            page = cwd / "site" / md.relative_to(cwd / "site-src").with_suffix("") / "index.html"
            page.parent.mkdir(parents=True, exist_ok=True)
            page.touch()
        return subprocess.CompletedProcess(command, status)

    status = 0
    monkeypatch.setattr(cli, "run_process", guides)
    root = ["--root", str(separate)]
    assert main([*root, "build-site", "--set", "qpda"]) == 0
    legacy = separate / "build/site"
    (legacy / "index.html").write_text('<qpdac-app data-sets="qpda">')
    shutil.rmtree(legacy / "sets/current")
    site = separate / "new"
    base = seed_results(site, legacy)
    artifact = separate / "build/viewer.zip"
    commit = "c" * 40
    install_viewer(site, artifact, commit, build_viewer(artifact, commit), "none")
    args = [*root, "publish-result", str(site), "--set", "second", "--base", base]
    status = 1
    assert main(args) == 2
    status = 0
    with monkeypatch.context() as patch:
        results = iter([{}, {"changed": "hash"}])

        def changed(path: Path) -> dict[str, str]:
            return next(results)

        patch.setattr(cli, "checksums", changed)
        assert main(args) == 2
    assert main(args) == 0
    assert (site / "sets/second/docs/index.html").is_file()
    assert not (separate / "output/versions/second").exists()
    assert (site / "ui/current").readlink().name == commit
