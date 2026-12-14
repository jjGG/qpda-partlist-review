"""Tests for reading Claude Code, pi, Codex and Gemini session files."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from qpda_partlist_review.errors import QpdaError
from qpda_partlist_review.sessions import (
    claude_project_name,
    codex_session_cwd,
    codex_session_meta,
    first_user_message,
    session_format,
    tool_calls,
)
from support import ALPHA_RUN, BETA_RUN, CODEX_ACCOUNT_ID, CODEX_RUN, CODEX_USER_ID, DATA


def _write(path: Path, records: list[dict[str, object]]) -> Path:
    path.write_text("".join(json.dumps(record) + "\n" for record in records), encoding="utf-8")
    return path


def _claude_user(content: object, meta: bool = False) -> dict[str, object]:
    record: dict[str, object] = {"type": "user", "message": {"role": "user", "content": content}}
    if meta:
        record["isMeta"] = True
    return record


def _codex_message(role: str, *texts: str) -> dict[str, object]:
    content = [{"type": "input_text", "text": text} for text in texts]
    return {
        "type": "response_item",
        "payload": {"type": "message", "role": role, "content": content},
    }


def test_fixture_formats_are_detected() -> None:
    assert session_format(DATA / "repo" / ALPHA_RUN / "session.jsonl") == "claude-code"
    assert session_format(DATA / "repo" / BETA_RUN / "session.jsonl") == "pi"
    assert session_format(DATA / "repo" / CODEX_RUN / "session.jsonl") == "codex"


def test_codex_fixture_skips_the_environment_context() -> None:
    found = first_user_message(DATA / "repo" / CODEX_RUN / "session.jsonl")
    recorded = (DATA / "repo" / CODEX_RUN / "prompt.md").read_text(encoding="utf-8")
    assert found.strip() == recorded.strip()


def test_codex_skips_injected_and_other_records(tmp_path: Path) -> None:
    session = _write(
        tmp_path / "s.jsonl",
        [
            {"type": "session_meta", "payload": {"cwd": "/w"}},
            {"type": "event_msg", "payload": {"type": "task_started"}},
            {"type": "response_item", "payload": None},
            {"type": "response_item", "payload": {"type": "function_call", "role": "user"}},
            _codex_message("developer", "You are Codex."),
            _codex_message("user", "  \n<environment_context>\n  <cwd>/w</cwd>\n"),
            _codex_message("user", "<user_instructions>be brief</user_instructions>"),
            _codex_message("user", "<skills_instructions>\n## Skills"),
            {
                "type": "response_item",
                "payload": {"type": "message", "role": "user", "content": [{"type": "text"}]},
            },
            _codex_message("user", "<not an injected tag>", "second block"),
            _codex_message("user", "later"),
        ],
    )
    assert session_format(session) == "codex"
    assert first_user_message(session) == "<not an injected tag>\nsecond block"


def test_codex_session_meta() -> None:
    meta = codex_session_meta(DATA / "repo" / CODEX_RUN / "session.jsonl")
    assert (meta["creator_user_id"], meta["creator_account_id"]) == (
        CODEX_USER_ID,
        CODEX_ACCOUNT_ID,
    )
    with pytest.raises(QpdaError, match="not a Codex session file"):
        codex_session_meta(DATA / "repo" / BETA_RUN / "session.jsonl")


def test_codex_session_cwd(tmp_path: Path) -> None:
    meta: dict[str, object] = {"type": "session_meta", "payload": {"cwd": "/w"}}
    assert codex_session_cwd(_write(tmp_path / "codex.jsonl", [meta])) == "/w"
    no_cwd: dict[str, object] = {"type": "session_meta", "payload": {"cwd": 7}}
    assert codex_session_cwd(_write(tmp_path / "no-cwd.jsonl", [no_cwd])) is None
    assert codex_session_cwd(DATA / "repo" / BETA_RUN / "session.jsonl") is None
    binary = tmp_path / "binary.jsonl"
    binary.write_bytes(b"\xff\n")
    assert codex_session_cwd(binary) is None


def test_claude_code_skips_meta_and_tool_results(tmp_path: Path) -> None:
    session = _write(
        tmp_path / "s.jsonl",
        [
            {"type": "queue-operation", "operation": "enqueue"},
            _claude_user("<local-command-caveat>x</local-command-caveat>", meta=True),
            _claude_user([{"type": "tool_result", "tool_use_id": "t1", "content": "out"}]),
            {"type": "user", "message": "not a mapping"},
            _claude_user(
                [{"type": "text", "text": "line one"}, "junk", {"type": "text", "text": "two"}]
            ),
            _claude_user("later"),
        ],
    )
    assert first_user_message(session) == "line one\ntwo"


def test_claude_code_string_content(tmp_path: Path) -> None:
    session = _write(tmp_path / "s.jsonl", [_claude_user("the prompt"), _claude_user("next")])
    assert first_user_message(session) == "the prompt"


def test_claude_code_content_of_unknown_shape_is_skipped(tmp_path: Path) -> None:
    session = _write(tmp_path / "s.jsonl", [_claude_user(42), _claude_user("the prompt")])
    assert first_user_message(session) == "the prompt"


def test_pi_skips_system_and_other_records(tmp_path: Path) -> None:
    session = _write(
        tmp_path / "s.jsonl",
        [
            {"type": "session", "version": 3, "id": "x", "cwd": "/w"},
            {"type": "model_change", "provider": "anthropic", "modelId": "m"},
            {"type": "message", "message": {"role": "system", "content": "system prompt"}},
            {"type": "message", "message": None},
            {"type": "message", "message": {"role": "user", "content": "the prompt"}},
        ],
    )
    assert session_format(session) == "pi"
    assert first_user_message(session) == "the prompt"


def test_blank_lines_are_ignored(tmp_path: Path) -> None:
    session = tmp_path / "s.jsonl"
    session.write_text('\n{"type": "user", "message": {"content": "hi"}}\n\n', encoding="utf-8")
    assert first_user_message(session) == "hi"


@pytest.mark.parametrize(
    ("content", "message"),
    [
        ('{"type": "summary"}\n', "unrecognized session format"),
        ('{"type": "user"\n', r"s.jsonl:1: invalid JSON"),
        ("[1, 2]\n", "expected a mapping"),
        ('{"type": "assistant", "message": {"content": "hi"}}\n', "no user message found"),
    ],
)
def test_unreadable_sessions_are_reported(tmp_path: Path, content: str, message: str) -> None:
    session = tmp_path / "s.jsonl"
    session.write_text(content, encoding="utf-8")
    with pytest.raises(QpdaError, match=message):
        first_user_message(session)


def test_missing_session_is_reported(tmp_path: Path) -> None:
    with pytest.raises(QpdaError, match="file not found"):
        session_format(tmp_path / "none.jsonl")


def test_claude_project_name_escapes_every_non_alphanumeric_character() -> None:
    assert claude_project_name(Path("/Users/me/my_project.v2")) == "-Users-me-my-project-v2"


def test_tool_calls_of_each_format(tmp_path: Path) -> None:
    claude = _write(
        tmp_path / "claude.jsonl",
        [
            _claude_user("Review."),
            {
                "type": "assistant",
                "message": {
                    "role": "assistant",
                    "content": [
                        {"type": "text", "text": "Reading."},
                        {"type": "tool_use", "name": "Read", "input": {"file_path": "src/a.R"}},
                    ],
                },
            },
        ],
    )
    pi = _write(
        tmp_path / "pi.jsonl",
        [
            {"type": "session", "version": 3},
            {
                "type": "message",
                "message": {
                    "role": "assistant",
                    "content": [
                        {"type": "toolCall", "name": "bash", "arguments": {"command": "ls"}}
                    ],
                },
            },
        ],
    )
    codex = _write(
        tmp_path / "codex.jsonl",
        [
            {"type": "session_meta", "payload": {"cwd": "/w"}},
            {
                "type": "response_item",
                "payload": {"type": "function_call", "name": "shell", "arguments": "nl -ba a.R"},
            },
            {
                "type": "response_item",
                "payload": {"type": "custom_tool_call", "name": "exec", "input": "ls"},
            },
            {
                "type": "response_item",
                "payload": {"type": "local_shell_call", "action": {"command": ["ls", "-a"]}},
            },
            {"type": "response_item", "payload": {"type": "function_call_output", "output": "ok"}},
        ],
    )
    assert tool_calls(claude) == ['Read {"file_path": "src/a.R"}']
    assert tool_calls(pi) == ['bash {"command": "ls"}']
    assert tool_calls(codex) == [
        'shell "nl -ba a.R"',
        'exec "ls"',
        'local_shell {"command": ["ls", "-a"]}',
    ]


def test_tool_calls_cut_long_arguments(tmp_path: Path) -> None:
    content = "x" * 400
    session = _write(
        tmp_path / "s.jsonl",
        [
            {
                "type": "assistant",
                "message": {
                    "role": "assistant",
                    "content": [
                        {
                            "type": "tool_use",
                            "name": "Write",
                            "input": {"file_path": "r.md", "content": content},
                        }
                    ],
                },
            }
        ],
    )
    (call,) = tool_calls(session)
    assert call == 'Write {"file_path": "r.md", "content": "' + "x" * 300 + '… (400 characters)"}'


@pytest.mark.parametrize(
    "stream",
    [
        [
            {"event": "init", "init": {"model": "other"}},
            {"event": "result", "result": {"status": "SUCCESS"}},
        ],
        [
            {"event": "init", "init": {"model": "gemini-test"}},
            {"event": "result", "result": {"status": "ERROR"}},
            {"event": "result", "result": {"status": "SUCCESS"}},
        ],
        [{"event": "step_update"}, {"event": "result", "result": {"status": "SUCCESS"}}],
        [{"event": "init", "init": {"model": "gemini-test"}}, {"event": "step_update"}],
    ],
)
def test_gemini_rejects_wrong_model_or_invalid_stream(
    tmp_path: Path, stream: list[dict[str, object]]
) -> None:
    header: dict[str, object] = {
        "type": "qpdac_input",
        "harness": "gemini",
        "model": "gemini-test",
        "prompt": "Review",
    }
    with pytest.raises(QpdaError, match="Antigravity"):
        first_user_message(_write(tmp_path / "session.jsonl", [header, *stream]))
