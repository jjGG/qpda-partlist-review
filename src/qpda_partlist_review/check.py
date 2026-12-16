"""The mechanical prompt check: did the run start from the prompt it recorded in prompt.md?"""

from __future__ import annotations

import difflib
import hashlib
from dataclasses import dataclass
from typing import TYPE_CHECKING

from qpda_partlist_review.errors import QpdaError
from qpda_partlist_review.fields import flag, mapping, read_yaml, text
from qpda_partlist_review.reports import ADVERSARY_FILE, REPORT_FILE
from qpda_partlist_review.runinfo import RUN_INFO_FILE
from qpda_partlist_review.sessions import first_user_message

if TYPE_CHECKING:
    from pathlib import Path

SESSION_FILE = "session.jsonl"
"""File name of the session copied next to a report."""

PROMPT_FILE = "prompt.md"
"""File name of the prompt a run started from, saved next to its report."""

SHARED_FILE = "shared.json"
"""Import record for a collaborator's verified primary report without a private session."""


def verify_shared(folder: Path, expected: str, prompt_check: str) -> bool:
    """Check the imported files and pinned prompt. Return whether the report is supplementary."""
    path = folder / SHARED_FILE
    record = mapping(read_yaml(path), str(path))
    hashes = mapping(record.get("files"), str(path))
    for name in (REPORT_FILE, PROMPT_FILE, RUN_INFO_FILE):
        file = folder / name
        if not file.is_file() or hashlib.sha256(file.read_bytes()).hexdigest() != text(
            hashes, name, str(path)
        ):
            msg = f"Missing or changed shared file: {file}"
            raise QpdaError(msg)
    prompt = (folder / PROMPT_FILE).read_text(encoding="utf-8")
    if prompt_check != "passed" or prompt.strip() != expected.strip():
        msg = "Shared review failed the original prompt check or differs from the pinned prompt"
        raise QpdaError(msg)
    return flag(record, "supplementary", str(path))


@dataclass(frozen=True)
class CheckResult:
    """Outcome of a prompt check.

    Attributes:
        passed: Whether the session's first user message equals the recorded prompt.
        expected: The recorded prompt, stripped of leading and trailing whitespace.
        found: The session's first user message, stripped the same way.
        diff: Unified diff from ``expected`` to ``found``; empty when they are equal.
    """

    passed: bool
    expected: str
    found: str
    diff: str

    def summary(self) -> str:
        """Return the outcome as one line, then any diff."""
        if self.passed:
            return f"passed: the session's first user message equals {PROMPT_FILE}\n"
        return (
            f"failed: the session's first user message differs from {PROMPT_FILE}\n\n{self.diff}\n"
        )


def run_report(run_dir: Path) -> Path:
    """Return the report file of a run directory: ``report.md`` or ``adversary.md``.

    Raises:
        QpdaError: If the directory has neither or both of ``report.md`` and
            ``adversary.md``.
    """
    review = (run_dir / REPORT_FILE).is_file()
    adversary = (run_dir / ADVERSARY_FILE).is_file()
    if review == adversary:
        msg = f"{run_dir}: expected exactly one of {REPORT_FILE} and {ADVERSARY_FILE}"
        raise QpdaError(msg)
    return run_dir / (REPORT_FILE if review else ADVERSARY_FILE)


def check_prompt(run_dir: Path) -> CheckResult:
    """Compare a run's first user message with the prompt the run recorded in ``prompt.md``.

    Only leading and trailing whitespace is ignored.

    Args:
        run_dir: Directory with ``report.md`` or ``adversary.md``, ``prompt.md`` and
            ``session.jsonl``.

    Returns:
        The check result.

    Raises:
        QpdaError: If the report, the recorded prompt or the session is missing or invalid; runs
            from before prompts were recorded have no ``prompt.md``.
    """
    run_report(run_dir)
    recorded = run_dir / PROMPT_FILE
    if not recorded.is_file():
        msg = f"{recorded}: not found; the run predates recorded prompts"
        raise QpdaError(msg)
    expected = recorded.read_text(encoding="utf-8").strip()
    found = first_user_message(run_dir / SESSION_FILE).strip()
    diff = "\n".join(
        difflib.unified_diff(
            expected.splitlines(),
            found.splitlines(),
            fromfile=f"expected ({PROMPT_FILE})",
            tofile=f"found ({SESSION_FILE})",
            lineterm="",
        )
    )
    return CheckResult(passed=expected == found, expected=expected, found=found, diff=diff)
