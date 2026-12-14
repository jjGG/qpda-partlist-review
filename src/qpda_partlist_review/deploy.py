"""Deploying the published site: copy ``build/site/`` to a web folder with rsync over SSH.

The target is not part of this repository; it is read from the environment.
"""

from __future__ import annotations

import os
import subprocess
from collections.abc import Callable
from pathlib import Path

from qpda_partlist_review.errors import QpdaError
from qpda_partlist_review.publish import PUBLISHED_SITE

SITE_DIR = PUBLISHED_SITE
"""Folder of the published site, relative to the repository root."""

TARGET_VARIABLE = "QPDA_DEPLOY_TARGET"
"""Environment variable naming the deploy target, as ``<user>@<host>:/<path>/``."""

MIN_PATH_DEPTH = 3
"""Fewest folders a target path must have; rsync deletes what the site does not contain."""

type CommandRunner = Callable[[list[str]], int]
"""Function running a command and returning its exit status."""


def parse_target(target: str) -> tuple[str, str, str]:
    """Split a deploy target into user, host and absolute path without a trailing slash.

    Raises:
        QpdaError: If the target is not ``<user>@<host>:/<path>`` or the path has fewer than
            three folders.
    """
    login, separator, path = target.partition(":")
    user, at, host = login.partition("@")
    path = path.rstrip("/")
    if not (separator and at and user and host and path.startswith("/")):
        msg = f"deploy target {target!r} must have the form <user>@<host>:/<path>/"
        raise QpdaError(msg)
    if len(Path(path).parts) - 1 < MIN_PATH_DEPTH:
        msg = f"deploy target path {path!r} must have at least {MIN_PATH_DEPTH} folders"
        raise QpdaError(msg)
    return user, host, path


def rsync_command(site: Path, target: str) -> list[str]:
    """Return the command that makes the target folder equal to the built site."""
    user, host, path = parse_target(target)
    return ["rsync", "-a", "--delete", f"{site}/", f"{user}@{host}:{path}/"]


def chmod_command(target: str) -> list[str]:
    """Return the command that makes the deployed files readable by the web server.

    Needed because rsync on macOS ignores ``--chmod``, and files copied with mode 600 are
    answered with status 403.
    """
    user, host, path = parse_target(target)
    return ["ssh", "-l", user, host, "chmod", "-R", "u=rwX,go=rX", path]


def run_command(command: list[str]) -> int:
    """Run a command and return its exit status.

    Raises:
        QpdaError: If the program is not on PATH.
    """
    try:
        return subprocess.run(command, stdin=subprocess.DEVNULL, check=False).returncode  # noqa: S603 (argument list, no shell)
    except FileNotFoundError as error:
        msg = f"{command[0]}: not found on PATH"
        raise QpdaError(msg) from error


def deploy(
    root: Path, target: str | None = None, runner: CommandRunner = run_command
) -> list[list[str]]:
    """Copy the built site to the deploy target and fix the file permissions.

    Args:
        root: Repository root.
        target: ``<user>@<host>:/<path>/``; defaults to ``$QPDA_DEPLOY_TARGET``.
        runner: Runs one command and returns its exit status.

    Returns:
        The commands that were run.

    Raises:
        QpdaError: If no target is given, the site has not been built, or a command fails.
    """
    target = target or os.environ.get(TARGET_VARIABLE)
    if not target:
        msg = f"no deploy target; set {TARGET_VARIABLE} to <user>@<host>:/<path>/"
        raise QpdaError(msg)
    site = root / SITE_DIR
    if not (site / "index.html").is_file():
        msg = f"{site / 'index.html'}: file not found; run make docs first"
        raise QpdaError(msg)
    commands = [rsync_command(site, target), chmod_command(target)]
    for command in commands:
        status = runner(command)
        if status != 0:
            msg = f"{' '.join(command)} exited with status {status}"
            raise QpdaError(msg)
    return commands
