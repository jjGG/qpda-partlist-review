"""Stand-in for the claude, pi and codex harnesses in the runner tests.

Called as ``python fake_harness.py <claude|pi|codex> <harness arguments...>``. With the single
argument ``--version`` it prints a version line as the real harness does. Otherwise, like the
real harness, it writes a session file whose first user message is the prompt (the last
argument, or ``$FAKE_PROMPT`` if set), prints its output events, and writes a report into the
working directory: the file ``$FAKE_REPORT``, saved as ``$FAKE_REPORT_NAME``, with ``RUN_DIR``
and ``HOME_DIR`` replaced by the working and home directories. codex also writes the
environment it saw to ``fake-env.json``. It exits with ``$FAKE_EXIT``.
"""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

VERSIONS = {"claude": "2.1.339 (Claude Code)", "pi": "1.8.0", "codex": "codex-cli 0.174.0"}
"""What ``<harness> --version`` prints."""

CODEX_USER_ID = "user-FAKEHARNESSUSER000000001"
"""``creator_user_id`` of the fake Codex session."""

CODEX_ACCOUNT_ID = "00000000-0000-4000-8000-0000000000bb"
"""``creator_account_id`` of the fake Codex session."""

ENVIRONMENT_KEYS = ("HOME", "CODEX_HOME", "R_LIBS_USER", "UV_CACHE_DIR", "PATH")
"""Variables codex records in ``fake-env.json``."""

type Records = list[dict[str, object]]


def _claude(prompt: str, cwd: Path) -> tuple[Path, Records, Records]:
    project = re.sub(r"[^A-Za-z0-9]", "-", str(cwd))
    folder = Path(os.environ["HOME"]) / ".claude" / "projects" / project
    records: Records = [
        {"type": "user", "cwd": str(cwd), "message": {"role": "user", "content": prompt}},
        {"type": "assistant", "message": {"role": "assistant", "content": "Done."}},
    ]
    usage = {"input_tokens": 10, "output_tokens": 5}
    events: Records = [
        {"type": "result", "harness": "claude", "total_cost_usd": 0.25, "usage": usage}
    ]
    return folder / "fake-session.jsonl", records, events


def _pi(prompt: str, cwd: Path, arguments: list[str]) -> tuple[Path, Records, Records]:
    folder = Path(arguments[arguments.index("--session-dir") + 1])
    records: Records = [
        {"type": "session", "version": 3, "id": "fake", "cwd": str(cwd)},
        {
            "type": "message",
            "message": {"role": "user", "content": [{"type": "text", "text": prompt}]},
        },
    ]
    return folder / "fake-session.jsonl", records, []


def _codex_message(role: str, text: str) -> dict[str, object]:
    content = [{"type": "input_text", "text": text}]
    return {
        "type": "response_item",
        "payload": {"type": "message", "role": role, "content": content},
    }


def _codex(prompt: str, cwd: Path) -> tuple[Path, Records, Records]:
    home = Path(os.environ["HOME"])
    folder = home / ".codex" / "sessions" / "2026" / "12" / "08"
    meta = {"creator_user_id": CODEX_USER_ID, "creator_account_id": CODEX_ACCOUNT_ID}
    records: Records = [
        {"type": "session_meta", "payload": {**meta, "cwd": str(cwd)}},
        _codex_message("developer", f"System skills in {home}/.codex/skills/.system"),
        _codex_message(
            "user", f"<environment_context>\n  <cwd>{cwd}</cwd>\n</environment_context>"
        ),
        _codex_message("user", prompt),
    ]
    environment = {key: os.environ.get(key) for key in ENVIRONMENT_KEYS}
    (cwd / "fake-env.json").write_text(json.dumps(environment), encoding="utf-8")
    events: Records = [
        {"type": "thread.started", "thread_id": "fake"},
        {"type": "turn.completed", "usage": {"input_tokens": 1, "output_tokens": 1}},
        {"type": "turn.completed", "usage": {"input_tokens": 100, "output_tokens": 20}},
    ]
    return folder / "rollout-2026-12-08T09-00-00-fake.jsonl", records, events


def main(argv: list[str]) -> int:
    """Act as the harness named by ``argv[0]``."""
    harness, arguments = argv[0], argv[1:]
    if arguments == ["--version"]:
        print(VERSIONS[harness])
        return 0
    cwd = Path.cwd()
    prompt = os.environ.get("FAKE_PROMPT", arguments[-1])
    if harness == "claude":
        session, records, events = _claude(prompt, cwd)
    elif harness == "pi":
        session, records, events = _pi(prompt, cwd, arguments)
    else:
        session, records, events = _codex(prompt, cwd)
    session.parent.mkdir(parents=True, exist_ok=True)
    session.write_text("".join(json.dumps(record) + "\n" for record in records), encoding="utf-8")
    report = Path(os.environ["FAKE_REPORT"]).read_text(encoding="utf-8")
    report = report.replace("RUN_DIR", str(cwd)).replace("HOME_DIR", os.environ["HOME"])
    (cwd / os.environ.get("FAKE_REPORT_NAME", "report.md")).write_text(report, encoding="utf-8")
    print("".join(json.dumps(event) + "\n" for event in events) or "Done.", end="")
    return int(os.environ.get("FAKE_EXIT", "0"))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
