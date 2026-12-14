"""Use the same Docker launcher in a Python installation and a bare checkout."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Sequence


def main(argv: Sequence[str] | None = None) -> int:
    """Forward arguments to the packaged launcher and propagate its exit status."""
    launcher = Path(__file__).with_name("qpdacdock")
    args = sys.argv[1:] if argv is None else argv
    command = ["bash", str(launcher), *args]
    return subprocess.run(command, check=False).returncode  # noqa: S603 (fixed launcher, separate args)
