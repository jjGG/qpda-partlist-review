"""Tests for building harness commands and running reviews with fake harnesses."""

from __future__ import annotations

import json
import os
import re
import subprocess
import time
from pathlib import Path

import pytest

from fake_harness import CODEX_ACCOUNT_ID, CODEX_USER_ID
from qpda_partlist_review.check import check_prompt
from qpda_partlist_review.errors import QpdaError
from qpda_partlist_review.prompts import render_prompt
from qpda_partlist_review.runinfo import load_run_info, model_slug
from qpda_partlist_review.runner import (
    CLAUDE_ALLOWED_TOOLS,
    Harness,
    RunRequest,
    check_draft,
    claude_command,
    claude_config_dir,
    codex_command,
    codex_environment,
    codex_home_default,
    find_claude_session,
    find_codex_session,
    find_pi_session,
    harness_usage,
    parse_harness,
    pi_agent_dir_default,
    pi_command,
    program_version,
    real_r_libs_user,
    repository_state,
    run,
    version_token,
)
from qpda_partlist_review.sessions import first_user_message, session_format, tool_calls
from support import (
    ALPHA_ADVERSARY_RUN,
    ALPHA_RUN,
    BETA_RUN,
    CODEX_RUN,
    DATA,
    FAKE_R_LIBS_USER,
    make_executable,
    replace_in,
)


def _linked_base(tmp_path: Path) -> Path:
    """Return a workdir base reached through a symlink, like /var on macOS."""
    real = tmp_path / "real-tmp"
    real.mkdir()
    link = tmp_path / "tmp"
    link.symlink_to(real, target_is_directory=True)
    return link


def _fake_report(tmp_path: Path, source: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    report = tmp_path / "fake-report.md"
    extra = "\nCloned into RUN_DIR/src/alphalib; cache in HOME_DIR/.cache.\n"
    report.write_text(source.read_text(encoding="utf-8") + extra, encoding="utf-8")
    monkeypatch.setenv("FAKE_REPORT", str(report))


def test_claude_command() -> None:
    assert claude_command("claude-opus-4-1", "do it") == [
        "claude",
        "-p",
        "--setting-sources",
        "project,local",
        "--permission-mode",
        "acceptEdits",
        "--allowedTools",
        ",".join(CLAUDE_ALLOWED_TOOLS),
        "--strict-mcp-config",
        "--system-prompt-snapshot",
        "on",
        "--model",
        "claude-opus-4-1",
        "--output-format",
        "stream-json",
        "--verbose",
        "do it",
    ]


def test_pi_command() -> None:
    command = pi_command(Path("/agent"), Path("/run"), "anthropic/claude", "do it")
    assert command == [
        "pi",
        "-p",
        "--no-context-files",
        "--no-skills",
        "--no-extensions",
        "--no-mcp",
        "--no-prompt-templates",
        "--agent-dir",
        "/agent",
        "--session-dir",
        "/run/session",
        "--model",
        "anthropic/claude",
        "do it",
    ]


def test_codex_command() -> None:
    assert codex_command("gpt-6.2-sol", "do it") == [
        "codex",
        "exec",
        "--ignore-user-config",
        "--skip-git-repo-check",
        "-s",
        "workspace-write",
        "-c",
        'approval_policy="never"',
        "-m",
        "gpt-6.2-sol",
        "--json",
        "do it",
    ]


def test_pi_model_needs_a_provider() -> None:
    with pytest.raises(QpdaError, match="<provider>/<model id>"):
        pi_command(Path("/a"), Path("/w"), "claude", "p")


def test_model_slug_and_harness_names() -> None:
    assert (
        model_slug("Anthropic/Claude-Sonnet-4-5:thinking") == "anthropic-claude-sonnet-4-5-thinking"
    )
    assert model_slug("gpt-6.2-sol") == "gpt-6-2-sol"
    assert parse_harness("pi") == "pi"
    assert parse_harness("codex") == "codex"
    with pytest.raises(QpdaError, match="unknown harness 'opencode'"):
        parse_harness("opencode")


def test_config_folders_follow_environment(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path / "claude"))
    monkeypatch.setenv("PI_CODING_AGENT_DIR", str(tmp_path / "pi"))
    monkeypatch.setenv("QPDA_CODEX_HOME", str(tmp_path / "codex"))
    assert claude_config_dir() == tmp_path / "claude"
    assert pi_agent_dir_default() == tmp_path / "pi"
    assert codex_home_default() == tmp_path / "codex"
    monkeypatch.delenv("CLAUDE_CONFIG_DIR")
    monkeypatch.delenv("PI_CODING_AGENT_DIR")
    monkeypatch.delenv("QPDA_CODEX_HOME")
    assert claude_config_dir() == Path.home() / ".claude"
    assert pi_agent_dir_default() == Path.home() / ".pi" / "agent"
    assert codex_home_default() == Path.home() / ".config" / "qpda" / "codex-home"


def test_codex_environment_replaces_home_and_passes_r_and_uv_through(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("HOME", str(tmp_path / "me"))
    monkeypatch.setenv("CODEX_HOME", str(tmp_path / "me" / ".codex"))
    monkeypatch.setenv("R_LIBS_USER", "~/R")
    monkeypatch.delenv("UV_CACHE_DIR", raising=False)
    environment = codex_environment(tmp_path / "codex-home", "/me/R/library")
    assert environment["HOME"] == str(tmp_path / "codex-home")
    assert "CODEX_HOME" not in environment
    assert environment["R_LIBS_USER"] == "/me/R/library"
    assert environment["UV_CACHE_DIR"] == str(tmp_path / "me" / ".cache" / "uv")
    assert environment["PATH"] == os.environ["PATH"]
    monkeypatch.setenv("UV_CACHE_DIR", "/elsewhere/uv")
    environment = codex_environment(tmp_path / "codex-home", None)
    assert environment["UV_CACHE_DIR"] == "/elsewhere/uv"
    assert environment["R_LIBS_USER"] == "~/R"


def test_real_r_libs_user_asks_rscript(fake_bin: Path, tmp_path: Path) -> None:
    assert real_r_libs_user() == FAKE_R_LIBS_USER
    make_executable(tmp_path / "bin", "Rscript", "echo /partial; exit 1")
    assert real_r_libs_user() is None
    make_executable(tmp_path / "bin", "Rscript", "exit 0")
    assert real_r_libs_user() is None


def test_real_r_libs_user_without_rscript(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("PATH", str(tmp_path / "empty"))
    assert real_r_libs_user() is None


def test_dry_run_copies_the_code_read_only_and_passes_the_whole_prompt(
    repo: Path, tmp_path: Path
) -> None:
    result = run(
        repo,
        RunRequest(
            "alpha", "normalisation", "claude-code", "opus", workdir_base=tmp_path, execute=False
        ),
    )
    assert result.destination is None
    assert result.run_dir.parent == tmp_path
    assert result.run_dir.name.startswith("qpda-run-")
    assert {path.name for path in result.run_dir.iterdir()} == {"src", ".qpdac-draft.json"}
    assert not os.access(result.run_dir / ".qpdac-draft.json", os.W_OK)
    assert "Bash(qpdac check-draft)" in CLAUDE_ALLOWED_TOOLS
    code = result.run_dir / "src" / "alphalib" / "R" / "normalise.R"
    assert code.read_text(encoding="utf-8").startswith("normalise <- function")
    assert not os.access(code, os.W_OK)
    assert not os.access(code.parent, os.W_OK)
    assert sorted(path.name for path in (result.run_dir / "src").iterdir()) == [
        "alphaapp",
        "alphalib",
    ]
    prompt = render_prompt(repo, "review", "alpha", "normalisation")
    assert list(result.command) == claude_command("opus", prompt)
    assert "- alphalib: https://example.org/alpha/alphalib at v1.2.0, commit a1b2" in prompt


def test_dry_run_of_pi_loads_no_skill(repo: Path, tmp_path: Path) -> None:
    result = run(
        repo,
        RunRequest(
            "beta",
            "normalisation",
            "pi",
            "anthropic/m",
            workdir_base=tmp_path,
            pi_agent_dir=tmp_path / "agent",
            execute=False,
        ),
    )
    command = list(result.command)
    assert "--skill" not in command
    assert command[command.index("--agent-dir") + 1] == str(tmp_path / "agent")
    assert command[command.index("--session-dir") + 1] == str(result.run_dir / "session")


@pytest.mark.parametrize("kind", ["review", "adversary"])
def test_codex_dry_run_has_only_code_and_draft_context(
    repo: Path, tmp_path: Path, kind: str
) -> None:
    report = repo / ALPHA_RUN / "report.md"
    result = run(
        repo,
        RunRequest(
            "alpha",
            "normalisation",
            "codex",
            "gpt-6.2-sol",
            kind="review" if kind == "review" else "adversary",
            report=None if kind == "review" else report,
            workdir_base=tmp_path,
            execute=False,
        ),
    )
    assert {path.name for path in result.run_dir.iterdir()} == {"src", ".qpdac-draft.json"}
    prompt = render_prompt(
        repo,
        "review" if kind == "review" else "adversary",
        "alpha",
        "normalisation",
        None if kind == "review" else report.parent,
    )
    assert list(result.command) == codex_command("gpt-6.2-sol", prompt)


def test_review_run_with_fake_claude(
    repo: Path, tmp_path: Path, fake_bin: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _fake_report(tmp_path, repo / ALPHA_RUN / "report.md", monkeypatch)
    result = run(
        repo,
        RunRequest(
            "alpha",
            "normalisation",
            "claude-code",
            "claude-opus-4-1",
            force=True,
            workdir_base=_linked_base(tmp_path),
        ),
    )
    destination = repo / ALPHA_RUN
    assert result.destination == destination
    report = (destination / "report.md").read_text(encoding="utf-8")
    assert "Cloned into <run-dir>/src/alphalib; cache in <home>/.cache." in report
    session = (destination / "session.jsonl").read_text(encoding="utf-8")
    assert '"cwd": "<run-dir>"' in session
    assert str(tmp_path) not in report + session
    assert (
        (result.run_dir / "harness.log").read_text(encoding="utf-8").startswith('{"type": "result"')
    )
    assert check_prompt(destination).passed
    assert (destination / "prompt.md").is_file()
    info = load_run_info(destination)
    assert info is not None
    assert (info.harness, info.harness_version, info.model) == (
        "claude-code",
        "2.1.339",
        "claude-opus-4-1",
    )
    assert (info.cost_usd, info.tokens) == (0.25, {"input_tokens": 10, "output_tokens": 5})
    assert info.prompt_check == "passed"
    assert re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", info.started)
    assert info.duration_s >= 0


def test_run_produces_report_for_an_excluded_section(
    repo: Path, tmp_path: Path, fake_bin: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    replace_in(repo / "tools/alpha.yaml", "papers:", "excluded_sections: [QP1]\npapers:")
    report = repo / ALPHA_RUN / "report.md"
    _fake_report(tmp_path, report, monkeypatch)
    report.unlink()

    result = run(
        repo,
        RunRequest(
            "alpha",
            "normalisation",
            "claude-code",
            "claude-opus-4-1",
            force=True,
            workdir_base=tmp_path,
        ),
    )

    assert result.destination == report.parent
    assert report.is_file()


@pytest.mark.usefixtures("verified")
@pytest.mark.parametrize("external", [True, False])
def test_adversary_rechecks_its_dependency_at_launch(
    repo: Path, tmp_path: Path, external: bool
) -> None:
    path = repo / CODEX_RUN / "report.md"
    if external:
        path = path.rename(tmp_path / "report.md")
    else:
        (path.parent / "prompt.md").unlink()
    with pytest.raises(QpdaError, match="from this round" if external else "prompt.md: not found"):
        run(
            repo,
            RunRequest(
                "alpha",
                "normalisation",
                "claude-code",
                "claude-opus-4-1",
                kind="adversary",
                report=path,
                workdir_base=tmp_path,
            ),
        )


def test_adversary_run_with_fake_pi(
    repo: Path, tmp_path: Path, fake_bin: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _fake_report(tmp_path, DATA / "repo" / ALPHA_ADVERSARY_RUN / "adversary.md", monkeypatch)
    replace_in(
        tmp_path / "fake-report.md",
        "  not_run:",
        "    - label: choice among several normalisation methods\n"
        "      outcome: confirmed\n"
        "      reason: Reviewed the documented methods.\n"
        "  not_run:",
    )
    monkeypatch.setenv("FAKE_REPORT_NAME", "adversary.md")
    (repo / ALPHA_ADVERSARY_RUN / "adversary.md").unlink()
    result = run(
        repo,
        RunRequest(
            "alpha",
            "normalisation",
            "pi",
            "anthropic/claude-sonnet-4-5",
            kind="adversary",
            report=repo / ALPHA_RUN / "report.md",
            force=True,
            workdir_base=tmp_path,
        ),
    )
    destination = repo / ALPHA_ADVERSARY_RUN
    assert result.destination == destination
    assert "<run-dir>/src" in (destination / "adversary.md").read_text(encoding="utf-8")
    assert check_prompt(destination).passed
    assert (destination / "prompt.md").is_file()
    info = load_run_info(destination)
    assert info is not None
    assert (info.harness_version, info.cost_usd, info.tokens) == ("1.8.0", None, None)


@pytest.mark.parametrize(
    ("prompt", "message"),
    [
        ("", "feature check mismatch.*choice among several normalisation methods"),
        ("Different prompt.", "prompt_check must match the recorded result"),
    ],
)
def test_invalid_adversary_is_rejected_before_saving(
    repo: Path,
    tmp_path: Path,
    fake_bin: Path,
    monkeypatch: pytest.MonkeyPatch,
    prompt: str,
    message: str,
) -> None:
    _fake_report(tmp_path, repo / ALPHA_ADVERSARY_RUN / "adversary.md", monkeypatch)
    monkeypatch.setenv("FAKE_REPORT_NAME", "adversary.md")
    if prompt:
        replace_in(repo / ALPHA_RUN / "session.jsonl", "Part: normalisation", prompt)
    destination = repo / ALPHA_ADVERSARY_RUN
    (destination / "adversary.md").unlink()
    with pytest.raises(QpdaError, match=message):
        run(
            repo,
            RunRequest(
                "alpha",
                "normalisation",
                "pi",
                "anthropic/claude-sonnet-4-5",
                kind="adversary",
                report=repo / ALPHA_RUN / "report.md",
                force=True,
                workdir_base=tmp_path,
            ),
        )
    assert not (destination / "adversary.md").exists()


def test_review_with_wrong_resolved_commit_is_rejected_before_saving(
    repo: Path, tmp_path: Path, fake_bin: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _fake_report(tmp_path, repo / ALPHA_RUN / "report.md", monkeypatch)
    replace_in(
        tmp_path / "fake-report.md",
        "commit: a1b2c3d4e5f60718293a4b5c6d7e8f9012345678",
        "commit: main",
    )
    with pytest.raises(QpdaError, match=r"alphalib.*at commit a1b2"):
        run(
            repo,
            RunRequest("alpha", "normalisation", "claude-code", "new-model", workdir_base=tmp_path),
        )
    assert not (repo / ALPHA_RUN.parent / "claude-code-new-model").exists()


def test_review_checks_only_component_pins_for_the_run(
    repo: Path, tmp_path: Path, fake_bin: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    replace_in(
        repo / "tools/alpha.yaml",
        "papers:",
        "  - name: uiapp\n    repository: https://example.org/uiapp\n    version: v1.0\n"
        "    licence: MIT\n    language: R\n    sections: [QP2]\npapers:",
    )
    _fake_report(tmp_path, repo / ALPHA_RUN / "report.md", monkeypatch)
    result = run(
        repo,
        RunRequest(
            "alpha",
            "normalisation",
            "claude-code",
            "claude-opus-4-1",
            force=True,
            workdir_base=tmp_path,
        ),
    )
    assert result.destination == repo / ALPHA_RUN


def test_run_info_records_a_failed_prompt_check(
    repo: Path, tmp_path: Path, fake_bin: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _fake_report(tmp_path, repo / ALPHA_RUN / "report.md", monkeypatch)
    monkeypatch.setenv("FAKE_PROMPT", "Review alpha, please.")
    run(
        repo,
        RunRequest(
            "alpha",
            "normalisation",
            "claude-code",
            "claude-opus-4-1",
            force=True,
            workdir_base=tmp_path,
        ),
        harness_version=lambda program: None,
    )
    info = load_run_info(repo / ALPHA_RUN)
    assert info is not None
    assert (info.prompt_check, info.harness_version) == ("failed", None)


def test_versions_are_read_from_the_programs(fake_bin: Path, tmp_path: Path) -> None:
    assert program_version("codex") == "0.174.0"
    assert program_version("claude") == "2.1.339"
    make_executable(tmp_path / "bin", "pi", "echo pi v1.9.0-rc.1 >&2")
    assert program_version("pi") == "1.9.0-rc.1"
    make_executable(tmp_path / "bin", "pi", "echo unknown")
    assert program_version("pi") is None
    assert program_version("no-such-program-qpda") is None
    assert version_token("codex-cli 0.174.0") == "0.174.0"


def test_harness_usage_reads_the_last_event(tmp_path: Path) -> None:
    log = tmp_path / "harness.log"
    lines = [
        "plain text",
        "[1, 2]",
        '{"type": "result", "total_cost_usd": 1.0, "usage": {"output_tokens": 1}}',
        '{"type": "turn.completed", "usage": {"output_tokens": 7}}',
        '{"type": "result", "total_cost_usd": 2, "usage": {"output_tokens": 2}}',
    ]
    log.write_text("\n".join(lines), encoding="utf-8")
    assert harness_usage("claude-code", log) == (2.0, {"output_tokens": 2})
    assert harness_usage("codex", log) == (None, {"output_tokens": 7})
    assert harness_usage("pi", log) == (None, None)
    log.write_text('{"type": "result", "total_cost_usd": true, "usage": 3}\n', encoding="utf-8")
    assert harness_usage("claude-code", log) == (None, None)


def test_review_run_with_fake_codex(
    repo: Path, tmp_path: Path, fake_bin: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _fake_report(tmp_path, repo / ALPHA_RUN / "report.md", monkeypatch)
    monkeypatch.setenv("CODEX_HOME", str(fake_bin / ".codex"))
    monkeypatch.delenv("UV_CACHE_DIR", raising=False)
    codex_home = tmp_path / "codex-home"
    result = run(
        repo,
        RunRequest(
            "alpha",
            "normalisation",
            "codex",
            "gpt-6.2-sol",
            force=True,
            workdir_base=_linked_base(tmp_path),
            codex_home=codex_home,
        ),
        r_libs_user=lambda: "/me/R/library",
    )
    destination = repo / CODEX_RUN
    assert result.destination == destination
    seen = json.loads((result.run_dir / "fake-env.json").read_text(encoding="utf-8"))
    assert seen == {
        "HOME": str(codex_home),
        "CODEX_HOME": None,
        "R_LIBS_USER": "/me/R/library",
        "UV_CACHE_DIR": str(fake_bin / ".cache" / "uv"),
        "PATH": os.environ["PATH"],
    }
    session = (destination / "session.jsonl").read_text(encoding="utf-8")
    assert '"creator_user_id": "<codex-user-id>"' in session
    assert '"creator_account_id": "<codex-account-id>"' in session
    assert "<codex-home>/.codex/skills/.system" in session
    assert '"cwd": "<run-dir>"' in session
    report = (destination / "report.md").read_text(encoding="utf-8")
    assert "Cloned into <run-dir>/src/alphalib; cache in <codex-home>/.cache." in report
    for secret in (CODEX_USER_ID, CODEX_ACCOUNT_ID, str(tmp_path)):
        assert secret not in report + session
    assert check_prompt(destination).passed
    assert (destination / "prompt.md").is_file()
    info = load_run_info(destination)
    assert info is not None
    assert (info.harness, info.harness_version, info.model) == ("codex", "0.174.0", "gpt-6.2-sol")
    assert (info.cost_usd, info.tokens) == (None, {"input_tokens": 100, "output_tokens": 20})


def test_codex_run_without_a_session_fails(
    repo: Path, tmp_path: Path, fake_bin: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _fake_report(tmp_path, repo / ALPHA_RUN / "report.md", monkeypatch)
    script = 'test "$1" = --version || cp "$FAKE_REPORT" report.md'
    make_executable(tmp_path / "bin", "codex", script)
    with pytest.raises(QpdaError, match=r"no Codex session for .* since the run started"):
        run(repo, RunRequest("alpha", "normalisation", "codex", "m", workdir_base=tmp_path))


@pytest.mark.parametrize(
    ("environment", "message"),
    [
        ({"FAKE_EXIT": "3"}, "claude exited with status 3"),
        ({"FAKE_REPORT_NAME": "notes.qmd"}, "the harness wrote no report.md"),
    ],
)
def test_failed_harness_runs_are_reported(
    repo: Path,
    tmp_path: Path,
    fake_bin: Path,
    monkeypatch: pytest.MonkeyPatch,
    environment: dict[str, str],
    message: str,
) -> None:
    _fake_report(tmp_path, repo / ALPHA_RUN / "report.md", monkeypatch)
    for key, value in environment.items():
        monkeypatch.setenv(key, value)
    with pytest.raises(QpdaError, match=message):
        run(
            repo, RunRequest("alpha", "normalisation", "claude-code", "opus", workdir_base=tmp_path)
        )


def test_report_on_another_tool_is_rejected(
    repo: Path, tmp_path: Path, fake_bin: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _fake_report(tmp_path, repo / ALPHA_RUN / "report.md", monkeypatch)
    with pytest.raises(QpdaError, match="reports on alpha/normalisation, not beta/normalisation"):
        run(repo, RunRequest("beta", "normalisation", "claude-code", "opus", workdir_base=tmp_path))


def test_missing_harness_is_reported(
    repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("PATH", str(tmp_path / "empty"))
    with pytest.raises(QpdaError, match="claude: not found on PATH"):
        run(
            repo, RunRequest("alpha", "normalisation", "claude-code", "opus", workdir_base=tmp_path)
        )


def test_report_argument_must_match_the_kind(repo: Path, tmp_path: Path) -> None:
    report = repo / ALPHA_RUN / "report.md"
    with pytest.raises(QpdaError, match="a review run takes no report"):
        run(
            repo,
            RunRequest("alpha", "normalisation", "pi", "a/m", report=report, workdir_base=tmp_path),
        )
    with pytest.raises(QpdaError, match="an adversary run needs the checked report"):
        run(
            repo,
            RunRequest(
                "alpha", "normalisation", "pi", "a/m", kind="adversary", workdir_base=tmp_path
            ),
        )


def test_adversary_inputs_are_validated(repo: Path, tmp_path: Path) -> None:
    with pytest.raises(QpdaError, match="reviews beta/normalisation, not alpha/normalisation"):
        run(
            repo,
            RunRequest(
                "alpha",
                "normalisation",
                "pi",
                "a/m",
                kind="adversary",
                report=repo / BETA_RUN / "report.md",
                workdir_base=tmp_path,
                execute=False,
            ),
        )
    for name, message in (
        ("prompt.md", r"prompt\.md: not found; the run predates recorded prompts"),
        ("session.jsonl", r"session\.jsonl: file not found"),
    ):
        (repo / ALPHA_RUN / name).unlink()
        with pytest.raises(QpdaError, match=message):
            run(
                repo,
                RunRequest(
                    "alpha",
                    "normalisation",
                    "pi",
                    "a/m",
                    kind="adversary",
                    report=repo / ALPHA_RUN / "report.md",
                    workdir_base=tmp_path,
                    execute=False,
                ),
            )


def test_sessions_must_exist(tmp_path: Path) -> None:
    with pytest.raises(QpdaError, match="no Claude Code session"):
        find_claude_session(tmp_path, tmp_path / ".claude")
    with pytest.raises(QpdaError, match="no pi session"):
        find_pi_session(tmp_path)


def test_newest_claude_session_is_chosen(tmp_path: Path) -> None:
    run_dir = tmp_path / "qpda-run-1"
    run_dir.mkdir()
    folder = tmp_path / ".claude" / "projects" / str(run_dir).replace("/", "-").replace("_", "-")
    folder.mkdir(parents=True)
    old, new = folder / "old.jsonl", folder / "new.jsonl"
    old.write_text("{}", encoding="utf-8")
    new.write_text("{}", encoding="utf-8")
    os.utime(old, (1_000_000, 1_000_000))
    assert find_claude_session(run_dir, tmp_path / ".claude") == new


def test_newest_codex_session_of_the_run_directory_is_chosen(tmp_path: Path) -> None:
    folder = tmp_path / ".codex" / "sessions" / "2026" / "12" / "08"
    folder.mkdir(parents=True)
    run_dir, other_dir = tmp_path / "run", tmp_path / "other-run"
    names = ("rollout-1.jsonl", "rollout-2.jsonl", "rollout-3.jsonl", "rollout-4.jsonl", "x.jsonl")
    old, new, parallel, broken, other = (folder / name for name in names)
    for path, cwd in ((old, run_dir), (new, run_dir), (parallel, other_dir), (other, run_dir)):
        meta = {"type": "session_meta", "payload": {"cwd": str(cwd)}}
        path.write_text(json.dumps(meta), encoding="utf-8")
    broken.write_text("{}", encoding="utf-8")
    start = time.time() - 10
    os.utime(old, (start - 100, start - 100))
    os.utime(new, (start + 5, start + 5))
    os.utime(parallel, (start + 8, start + 8))
    assert find_codex_session(tmp_path, start, run_dir) == new
    assert find_codex_session(tmp_path, start, other_dir) == parallel
    os.utime(new, (start - 100, start - 100))
    with pytest.raises(QpdaError, match="no Codex session for"):
        find_codex_session(tmp_path, start, run_dir)


def test_run_stops_a_harness_that_exceeds_the_time_limit(
    repo: Path, tmp_path: Path, fake_bin: Path
) -> None:
    make_executable(tmp_path / "bin", "pi", 'test "$1" = --version || sleep 30')
    with pytest.raises(QpdaError, match=r"pi stopped after 0\.2 s"):
        run(
            repo,
            RunRequest(
                "alpha", "normalisation", "pi", "anthropic/m", workdir_base=tmp_path, timeout_s=0.2
            ),
        )


def test_repository_state(tmp_path: Path) -> None:
    assert repository_state(tmp_path) == (None, None)
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    (tmp_path / "a.txt").write_text("a", encoding="utf-8")
    git = ["git", "-C", str(tmp_path), "-c", "user.name=t", "-c", "user.email=t@example.org"]
    subprocess.run([*git, "add", "a.txt"], check=True)
    subprocess.run([*git, "commit", "-q", "-m", "a"], check=True)
    commit, dirty = repository_state(tmp_path)
    assert commit is not None
    assert len(commit) == 40
    assert dirty is False
    (tmp_path / "a.txt").write_text("b", encoding="utf-8")
    assert repository_state(tmp_path) == (commit, True)


def test_claude_command_with_effort() -> None:
    command = claude_command("claude-opus-4-1", "do it", effort="medium")
    assert command[command.index("--effort") + 1] == "medium"
    assert command[-1] == "do it"
    assert "--effort" not in claude_command("claude-opus-4-1", "do it")


@pytest.mark.parametrize(("harness", "effort"), [("pi", "medium"), ("claude-code", "extreme")])
def test_effort_is_for_claude_code_and_from_a_fixed_list(
    repo: Path, tmp_path: Path, harness: Harness, effort: str
) -> None:
    with pytest.raises(QpdaError, match="effort is one of low, medium, high, xhigh, max"):
        run(
            repo,
            RunRequest(
                "alpha", "normalisation", harness, "a/m", workdir_base=tmp_path, effort=effort
            ),
        )


def test_effort_is_recorded_in_run_json(
    repo: Path, tmp_path: Path, fake_bin: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _fake_report(tmp_path, repo / ALPHA_RUN / "report.md", monkeypatch)
    result = run(
        repo,
        RunRequest(
            "alpha",
            "normalisation",
            "claude-code",
            "claude-opus-4-1",
            force=True,
            workdir_base=_linked_base(tmp_path),
            effort="medium",
        ),
    )
    assert result.destination is not None
    info = load_run_info(result.destination)
    assert info is not None
    assert info.effort == "medium"
    assert info.model_label() == "claude-opus-4-1, effort medium"


def test_a_saved_session_is_not_replaced_without_force(
    repo: Path, tmp_path: Path, fake_bin: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _fake_report(tmp_path, repo / ALPHA_RUN / "report.md", monkeypatch)
    session = (repo / ALPHA_RUN / "session.jsonl").read_bytes()
    with pytest.raises(QpdaError, match="holds a session, which git does not keep"):
        run(
            repo,
            RunRequest(
                "alpha", "normalisation", "claude-code", "claude-opus-4-1", workdir_base=tmp_path
            ),
        )
    assert (repo / ALPHA_RUN / "session.jsonl").read_bytes() == session
    assert not list(tmp_path.glob("qpda-run-*"))


def test_every_run_redacts_the_local_model_hosts(
    repo: Path, tmp_path: Path, fake_bin: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    agent_dir = tmp_path / "pi-agent"
    agent_dir.mkdir()
    providers = {"local": {"baseUrl": "http://fgcz-c-999.example.org:8000/v1"}}
    (agent_dir / "models.json").write_text(json.dumps({"providers": providers}), encoding="utf-8")
    report = tmp_path / "fake-report.md"
    source = (repo / ALPHA_RUN / "report.md").read_text(encoding="utf-8")
    report.write_text(source + "\nTimed out at fgcz-c-999.example.org:8000.\n", encoding="utf-8")
    monkeypatch.setenv("FAKE_REPORT", str(report))
    monkeypatch.setenv("FAKE_PROMPT", "Reviewed session: fgcz-c-999.example.org:8000 timed out.")
    monkeypatch.setenv("CODEX_HOME", str(fake_bin / ".codex"))
    run(
        repo,
        RunRequest(
            "alpha",
            "normalisation",
            "codex",
            "gpt-6.2-sol",
            workdir_base=tmp_path,
            codex_home=tmp_path / "codex-home",
            pi_agent_dir=agent_dir,
            force=True,
        ),
    )
    saved = (repo / CODEX_RUN / "report.md").read_text(encoding="utf-8")
    saved_session = (repo / CODEX_RUN / "session.jsonl").read_text(encoding="utf-8")
    assert "Timed out at <pi-provider-host>:8000." in saved
    assert "<pi-provider-host>:8000 timed out" in saved_session
    assert "fgcz-c-999" not in saved + saved_session


def test_gemini_run(gemini_repo: Path, tmp_path: Path) -> None:
    result = run(
        gemini_repo, RunRequest("alpha", "general", "gemini", "gemini-test", workdir_base=tmp_path)
    )
    dest = gemini_repo / "reviews/alpha/general/gemini-gemini-test"
    assert result.destination == dest
    prompt = (gemini_repo / "example.md.prompt").read_text()
    assert "# Required standard IDs" in prompt
    assert result.command == (
        "agy",
        "--model",
        "gemini-test",
        "-p",
        prompt,
        "--output-format",
        "stream-json",
    )
    session = dest / "session.jsonl"
    assert session_format(session) == "gemini"
    assert first_user_message(session) == prompt
    assert tool_calls(session) == ['read {"path": "src"}']
    assert check_prompt(dest).passed
    info = load_run_info(dest)
    assert info is not None
    assert (info.harness, info.model, info.harness_version) == ("gemini", "gemini-test", "1.2.3")
    assert info.tokens == {"output_tokens": 37}
    replace_in(dest / "prompt.md", "Task", "Changed")
    assert not check_prompt(dest).passed


@pytest.mark.parametrize(
    ("mode", "message"),
    [
        ("missing", "wrote no report"),
        ("symlink", "wrote no report"),
        ("stop", "exited with status 6"),
        ("incomplete", "incomplete Antigravity"),
        ("limit", "did not confirm"),
        ("bad-stream", "invalid JSON"),
    ],
)
def test_unsuccessful_gemini_session(
    gemini_repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mode: str, message: str
) -> None:
    monkeypatch.setenv("MODE", mode)
    request = RunRequest("alpha", "general", "gemini", "gemini-test", workdir_base=tmp_path)
    with pytest.raises(QpdaError, match=message):
        run(gemini_repo, request)
    assert not (gemini_repo / "reviews/alpha/general/gemini-gemini-test").exists()


@pytest.mark.parametrize(("old", "new"), [("tool: alpha", "tool: beta"), ("G1.3", "G1.0")])
def test_retry_invalid_gemini_report(gemini_repo: Path, tmp_path: Path, old: str, new: str) -> None:
    report = gemini_repo / "example.md"
    original = report.read_text(encoding="utf-8")
    replace_in(report, old, new)
    request = RunRequest("alpha", "general", "gemini", "gemini-test", workdir_base=tmp_path)
    with pytest.raises(QpdaError):
        run(gemini_repo, request)
    report.write_text(original, encoding="utf-8")
    assert run(gemini_repo, request).destination is not None


@pytest.mark.parametrize("adversary", [False, True])
def test_chapter_draft_repair(
    repo: Path,
    verified: None,
    tmp_path: Path,
    adversary: bool,
) -> None:
    primary = repo / ALPHA_RUN / "report.md"
    request = RunRequest(
        "alpha",
        "normalisation",
        "pi",
        "demo/check",
        kind="adversary" if adversary else "review",
        report=primary if adversary else None,
        workdir_base=tmp_path,
        execute=False,
    )
    result = run(repo, request)
    if adversary:
        original = repo / ALPHA_ADVERSARY_RUN / "adversary.md"
        good = original.read_text()
        bad = good.replace('prompt_check: "passed"', 'prompt_check: "failed"')
        error = "prompt_check must match"
    else:
        original = primary
        header, body = original.read_text().split("  not_run:", 1)
        good = header.split("  features:", 1)[0] + "  not_run:" + body
        bad = good.replace('verdict: "Y"', 'verdict: "maybe"')
        error = "maybe"
    path = result.run_dir / original.name
    path.write_text(bad)
    with pytest.raises(QpdaError, match=error):
        check_draft(result.run_dir)
    url = "https://example.org/alpha/alphalib/blob/a1b2c3d4e5f60718293a4b5c6d7e8f9012345678/R/normalise.R"
    path.write_text(f"{good}\n[method]({url}#L1-L7)\n")
    with pytest.raises(QpdaError, match="line 7"):
        check_draft(result.run_dir)
    path.write_text(f"{good}\n[method]({url}#L1)\n")
    assert check_draft(result.run_dir) == path
    assert not (result.run_dir / "run.json").exists()


def test_draft_needs_runner_context(tmp_path: Path) -> None:
    with pytest.raises(QpdaError, match="original QPDAC run directory"):
        check_draft(tmp_path)
