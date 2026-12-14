"""Tests for redacting local paths."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from qpda_partlist_review.errors import QpdaError
from qpda_partlist_review.redact import (
    codex_replacements,
    default_replacements,
    pi_endpoint_replacements,
    redact_file,
    redact_pi_settings,
    redact_text,
)
from support import BETA_RUN, CODEX_ACCOUNT_ID, CODEX_RUN, CODEX_USER_ID, DATA


def test_longer_keys_are_replaced_first() -> None:
    text = "cd /home/me/runs/qpda-run-1/src; ls /home/me; ls /home/me/runs/qpda-run-1"
    replacements = {"/home/me": "<home>", "/home/me/runs/qpda-run-1": "<run-dir>", "": "x"}
    redacted, applied = redact_text(text, replacements)
    assert redacted == "cd <run-dir>/src; ls <home>; ls <run-dir>"
    assert applied == ["/home/me/runs/qpda-run-1 -> <run-dir>: 2", "/home/me -> <home>: 1"]


def test_nothing_to_redact() -> None:
    assert redact_text("no paths here", {"/home/me": "<home>"}) == ("no paths here", [])


def test_default_replacements_cover_resolved_and_escaped_run_dir(tmp_path: Path) -> None:
    real = tmp_path / "real"
    real.mkdir()
    link = tmp_path / "link"
    link.symlink_to(real, target_is_directory=True)
    run_dir = link / "qpda-run-abc"
    run_dir.mkdir()
    home = tmp_path / "home"
    replacements = default_replacements(run_dir, home)
    assert replacements[str(run_dir)] == "<run-dir>"
    assert replacements[str(run_dir.resolve())] == "<run-dir>"
    assert any(key.endswith("-link-qpda-run-abc") for key in replacements)
    assert replacements[str(home)] == "<home>"


def test_default_home_is_the_user_home(tmp_path: Path) -> None:
    assert str(Path.home()) in default_replacements(tmp_path)


def test_redact_file_rewrites_only_when_needed(tmp_path: Path) -> None:
    path = tmp_path / "session.jsonl"
    path.write_text('{"cwd": "/w/qpda-run-1"}\n', encoding="utf-8")
    assert redact_file(path, {"/w/qpda-run-1": "<run-dir>"}) == ["/w/qpda-run-1 -> <run-dir>: 1"]
    assert path.read_text(encoding="utf-8") == '{"cwd": "<run-dir>"}\n'
    assert redact_file(path, {"/elsewhere": "<x>"}) == []


def test_codex_ids_and_home_are_replaced(tmp_path: Path) -> None:
    session = tmp_path / "session.jsonl"
    shutil.copyfile(DATA / "repo" / CODEX_RUN / "session.jsonl", session)
    real = tmp_path / "real-codex-home"
    real.mkdir()
    codex_home = tmp_path / "codex-home"
    codex_home.symlink_to(real, target_is_directory=True)
    with session.open("a", encoding="utf-8") as stream:
        stream.write(
            f'{{"skills": "{codex_home}/.codex/skills/.system", "id": "{CODEX_USER_ID}"}}\n'
        )
    replacements = codex_replacements(session, codex_home)
    assert replacements[str(real)] == "<codex-home>"
    applied = redact_file(session, default_replacements(tmp_path / "run", tmp_path) | replacements)
    assert f"{CODEX_USER_ID} -> <codex-user-id>: 2" in applied
    assert f"{CODEX_ACCOUNT_ID} -> <codex-account-id>: 1" in applied
    assert f"{codex_home} -> <codex-home>: 1" in applied
    redacted = session.read_text(encoding="utf-8")
    assert '"creator_user_id": "<codex-user-id>"' in redacted
    assert '"creator_account_id": "<codex-account-id>"' in redacted
    assert '"<codex-home>/.codex/skills/.system"' in redacted
    assert CODEX_USER_ID not in redacted
    assert CODEX_ACCOUNT_ID not in redacted


def test_codex_session_without_ids(tmp_path: Path) -> None:
    session = tmp_path / "session.jsonl"
    session.write_text('{"type": "session_meta", "payload": {"creator_user_id": ""}}\n')
    assert set(codex_replacements(session, tmp_path).values()) == {"<codex-home>"}


def test_codex_replacements_need_a_codex_session() -> None:
    with pytest.raises(QpdaError, match="not a Codex session file"):
        codex_replacements(DATA / "repo" / BETA_RUN / "session.jsonl", Path("/codex-home"))


def test_repository_folder_is_replaced(tmp_path: Path) -> None:
    home, run_dir = tmp_path / "home", tmp_path / "run"
    repository = home / "projects" / "qpda"
    replacements = default_replacements(run_dir, home=home, repository=repository)
    text, _ = redact_text(f"skill at {repository}/skills/x and {home}/.cache", replacements)
    assert text == "skill at <repository>/skills/x and <home>/.cache"


def test_pi_provider_settings_are_redacted_from_command_output(tmp_path: Path) -> None:
    endpoint = "http://private.example.org:8000/v1"
    settings = {"providers": {"local-model": {"baseUrl": endpoint, "apiKey": "none"}}}
    (tmp_path / "models.json").write_text(json.dumps(settings), encoding="utf-8")
    prompt = json.dumps({"message": {"role": "user", "content": "Review the tool"}})
    result = f"Settings:\n{json.dumps(settings)}\nReferenced host: private.example.org\nnone"
    record = {"message": {"role": "toolResult", "content": [{"type": "text", "text": result}]}}
    session = tmp_path / "session.jsonl"
    session.write_text(f"{prompt}\n{json.dumps(record)}\n", encoding="utf-8")

    redact_pi_settings(session, pi_endpoint_replacements(tmp_path))

    kept_prompt, cleaned_result = session.read_text(encoding="utf-8").splitlines()
    assert kept_prompt == prompt
    assert json.loads(cleaned_result)["message"]["content"][0]["text"] == (
        'Settings:\n{"providers": {"local-model": {"baseUrl": "<pi-provider-url>", '
        '"apiKey": "<pi-provider-key>"}}}\nReferenced host: <pi-provider-host>\nnone'
    )


def test_pi_endpoints_need_a_host(tmp_path: Path) -> None:
    assert pi_endpoint_replacements(tmp_path) == {}
    providers = {
        "local": {"baseUrl": "http://gpu.example.org:8000/v1"},
        "relative": {"baseUrl": "/v1"},
        "numeric": {"baseUrl": 8000},
        "broken": "not a mapping",
    }
    (tmp_path / "models.json").write_text(json.dumps({"providers": providers}), encoding="utf-8")
    assert pi_endpoint_replacements(tmp_path) == {
        "http://gpu.example.org:8000/v1": "<pi-provider-url>",
        "gpu.example.org": "<pi-provider-host>",
    }


def test_api_keys_are_removed_only_from_text_blocks_of_tool_results(tmp_path: Path) -> None:
    endpoint = "http://private.example.org:8000/v1"
    settings = json.dumps({"providers": {"local": {"baseUrl": endpoint, "apiKey": "secret"}}})
    prompt = {"message": {"role": "user", "content": f"Use {settings}"}}
    blocks: list[object] = [{"type": "image"}, "junk", {"type": "text", "text": settings}]
    result = {"message": {"role": "toolResult", "content": blocks}}
    session = tmp_path / "session.jsonl"
    session.write_text(f"{json.dumps(prompt)}\n{json.dumps(result)}\n", encoding="utf-8")

    redact_pi_settings(session, {endpoint: "<pi-provider-url>"})

    kept_prompt, cleaned_result = map(json.loads, session.read_text(encoding="utf-8").splitlines())
    redacted = settings.replace(endpoint, "<pi-provider-url>")
    assert kept_prompt["message"]["content"] == f"Use {redacted}"
    assert cleaned_result["message"]["content"] == [
        {"type": "image"},
        "junk",
        {"type": "text", "text": redacted.replace('"secret"', '"<pi-provider-key>"')},
    ]


def test_pi_session_is_left_alone_without_its_endpoints(tmp_path: Path) -> None:
    redact_pi_settings(tmp_path / "never-read.jsonl", {})
    session = tmp_path / "session.jsonl"
    content = '{"message": {"role": "user", "content": "http://other.example.org"}}\n'
    session.write_text(content, encoding="utf-8")
    session.chmod(0o444)
    redact_pi_settings(session, {"http://private.example.org:8000/v1": "<pi-provider-url>"})
    assert session.read_text(encoding="utf-8") == content
