"""Reading harness session files (Claude Code, pi and Codex JSONL)."""

from __future__ import annotations

import json
import re
from typing import TYPE_CHECKING, Literal, cast

from qpda_partlist_review.errors import QpdaError
from qpda_partlist_review.fields import as_mapping, mapping

if TYPE_CHECKING:
    from pathlib import Path

type SessionFormat = Literal["claude-code", "pi", "codex"]
"""Session file formats: Claude Code project JSONL, pi session JSONL (version 3), or Codex
rollout JSONL."""

INJECTED_TAG = re.compile(r"<[a-z_]+>")
"""Start of a Codex user message the harness injects, such as ``<environment_context>``."""


def claude_project_name(cwd: Path) -> str:
    """Return the folder name Claude Code uses under ``~/.claude/projects`` for ``cwd``.

    Claude Code replaces every character that is not an ASCII letter or digit by "-"; for
    example ``/Users/me/my_project`` becomes ``-Users-me-my-project``.
    """
    return re.sub(r"[^A-Za-z0-9]", "-", str(cwd))


def session_format(path: Path) -> SessionFormat:
    """Detect the format of a session file.

    Args:
        path: JSONL session file.

    Returns:
        "pi" if the first record is a pi session header, "codex" if it is a Codex
        ``session_meta`` record, "claude-code" if the file has Claude Code user or assistant
        records.

    Raises:
        QpdaError: If the file is missing, not JSONL, or in neither format.
    """
    return _detect(_records(path), path)


def first_user_message(path: Path) -> str:
    """Return the text of the first user message in a session file.

    Claude Code records skipped: meta records (``isMeta: true``) and user records without text
    blocks, such as tool results. pi records skipped: every message whose role is not "user".
    Codex records skipped: everything but user ``message`` response items, and user messages
    Codex injects, whose stripped text starts with a tag such as ``<environment_context>``.
    The text blocks of a message are joined with newlines.

    Args:
        path: JSONL session file in Claude Code, pi or Codex format.

    Returns:
        The message text, as recorded.

    Raises:
        QpdaError: If the file is unreadable or has no user message.
    """
    records = _records(path)
    readers = {"pi": _pi_user_text, "codex": _codex_user_text, "claude-code": _claude_user_text}
    messages = (readers[_detect(records, path)](record) for record in records)
    for message in messages:
        if message is not None:
            return message
    msg = f"{path}: no user message found"
    raise QpdaError(msg)


ARGUMENT_LIMIT = 300
"""Longest argument value a tool-call line keeps; longer ones, such as written files, are cut."""


def tool_calls(path: Path) -> list[str]:
    """Return the tool calls of a session, one line each: the tool's name and its arguments.

    Claude Code: ``tool_use`` blocks of assistant messages. pi: ``toolCall`` blocks of assistant
    messages. Codex: ``function_call``, ``custom_tool_call`` and ``local_shell_call`` response
    items. String values longer than ``ARGUMENT_LIMIT`` characters are cut and marked with
    their length.

    Args:
        path: JSONL session file in Claude Code, pi or Codex format.

    Returns:
        ``<name> <arguments as JSON>`` per call, in session order.

    Raises:
        QpdaError: If the file is unreadable.
    """
    records = _records(path)
    readers = {"pi": _pi_calls, "codex": _codex_calls, "claude-code": _claude_calls}
    reader = readers[_detect(records, path)]
    return [
        f"{name} {json.dumps(_shortened(arguments), ensure_ascii=False)}"
        for record in records
        for name, arguments in reader(record)
    ]


def codex_session_meta(path: Path) -> dict[str, object]:
    """Return the payload of a Codex session's first record, ``session_meta``.

    Raises:
        QpdaError: If the file is unreadable or not a Codex session.
    """
    records = _records(path)
    if _detect(records, path) != "codex":
        msg = f"{path}: not a Codex session file"
        raise QpdaError(msg)
    return mapping(records[0].get("payload"), f"{path}:1: payload")


def codex_session_cwd(path: Path) -> str | None:
    """Return the working directory a Codex session file records, or None.

    None when the file is not a Codex session, is unreadable, or records no directory.
    """
    try:
        cwd = codex_session_meta(path).get("cwd")
    except (QpdaError, UnicodeDecodeError):
        return None
    return cwd if isinstance(cwd, str) else None


def _records(path: Path) -> list[dict[str, object]]:
    if not path.is_file():
        msg = f"{path}: file not found"
        raise QpdaError(msg)
    records: list[dict[str, object]] = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            value: object = json.loads(line)
        except json.JSONDecodeError as error:
            msg = f"{path}:{number}: invalid JSON: {error}"
            raise QpdaError(msg) from error
        records.append(mapping(value, f"{path}:{number}"))
    return records


def _detect(records: list[dict[str, object]], path: Path) -> SessionFormat:
    first = records[0].get("type") if records else None
    if first == "session":
        return "pi"
    if first == "session_meta":
        return "codex"
    if any(record.get("type") in ("user", "assistant") for record in records):
        return "claude-code"
    msg = f"{path}: neither a Claude Code, a pi nor a Codex session file"
    raise QpdaError(msg)


def _claude_user_text(record: dict[str, object]) -> str | None:
    if record.get("type") != "user" or record.get("isMeta") is True:
        return None
    message = as_mapping(record.get("message"))
    if message is None:
        return None
    return _content_text(message.get("content"))


def _pi_user_text(record: dict[str, object]) -> str | None:
    if record.get("type") != "message":
        return None
    message = as_mapping(record.get("message"))
    if message is None or message.get("role") != "user":
        return None
    return _content_text(message.get("content"))


def _codex_user_text(record: dict[str, object]) -> str | None:
    if record.get("type") != "response_item":
        return None
    payload = as_mapping(record.get("payload"))
    if payload is None or payload.get("type") != "message" or payload.get("role") != "user":
        return None
    text = _content_text(payload.get("content"), block_type="input_text")
    if text is None or INJECTED_TAG.match(text.strip()):
        return None
    return text


def _claude_calls(record: dict[str, object]) -> list[tuple[str, object]]:
    message = as_mapping(record.get("message")) if record.get("type") == "assistant" else None
    return _blocks(message, "tool_use", "input")


def _pi_calls(record: dict[str, object]) -> list[tuple[str, object]]:
    message = as_mapping(record.get("message")) if record.get("type") == "message" else None
    if message is None or message.get("role") != "assistant":
        return []
    return _blocks(message, "toolCall", "arguments")


def _codex_calls(record: dict[str, object]) -> list[tuple[str, object]]:
    payload = as_mapping(record.get("payload")) if record.get("type") == "response_item" else None
    if payload is None:
        return []
    kind = payload.get("type")
    if kind == "function_call":
        return [(str(payload.get("name")), payload.get("arguments"))]
    if kind == "custom_tool_call":
        return [(str(payload.get("name")), payload.get("input"))]
    if kind == "local_shell_call":
        return [("local_shell", payload.get("action"))]
    return []


def _blocks(
    message: dict[str, object] | None, block_type: str, key: str
) -> list[tuple[str, object]]:
    content = message.get("content") if message is not None else None
    if not isinstance(content, list):
        return []
    calls: list[tuple[str, object]] = []
    for item in cast("list[object]", content):
        block = as_mapping(item) or {}
        if block.get("type") == block_type:
            calls.append((str(block.get("name")), block.get(key)))
    return calls


def _shortened(value: object) -> object:
    if isinstance(value, str) and len(value) > ARGUMENT_LIMIT:
        return f"{value[:ARGUMENT_LIMIT]}… ({len(value)} characters)"
    if isinstance(value, dict):
        return {
            str(key): _shortened(item) for key, item in cast("dict[object, object]", value).items()
        }
    if isinstance(value, list):
        return [_shortened(item) for item in cast("list[object]", value)]
    return value


def _content_text(content: object, block_type: str = "text") -> str | None:
    """Return the text of a message content: a string, or the joined text blocks of a list.

    Args:
        content: The message content.
        block_type: Type of the blocks holding text: "text" (Claude Code, pi) or
            "input_text" (Codex).
    """
    if isinstance(content, str):
        return content
    if not isinstance(content, list):
        return None
    texts: list[str] = []
    for item in cast("list[object]", content):
        block = as_mapping(item) or {}
        value = block.get("text")
        if block.get("type") == block_type and isinstance(value, str):
            texts.append(value)
    return "\n".join(texts) if texts else None
