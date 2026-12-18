"""Running a review or adversary review in a fresh directory through a harness.

The command builders are pure functions; :func:`run` renders the prompt, creates the run
directory with read-only copies of the tool's clones, optionally executes the harness there,
and copies the prompt and the redacted report and session into ``reviews/``, with the run's
metadata in ``run.json``.
"""

from __future__ import annotations

import datetime as dt
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
from collections.abc import Callable
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Literal

from qpda_partlist_review.assemble import Evidence
from qpda_partlist_review.check import FEATURES_FILE, PROMPT_FILE, SESSION_FILE, check_prompt
from qpda_partlist_review.citations import check_report_citations
from qpda_partlist_review.clones import Clone, clone_tool, copy_sources
from qpda_partlist_review.errors import QpdaError
from qpda_partlist_review.feature_checks import (
    EXTENSION,
    STRUCTURAL,
    FeatureCheck,
    configured_checker,
    resolve_check,
    validate_check,
)
from qpda_partlist_review.features import Scan, scan_task, validate_scan
from qpda_partlist_review.fields import as_mapping, mapping, mappings, optional_text, text
from qpda_partlist_review.partlist import load_partlist
from qpda_partlist_review.prompts import PromptKind, render_prompt
from qpda_partlist_review.redact import (
    codex_replacements,
    default_replacements,
    pi_endpoint_replacements,
    redact_file,
    redact_pi_settings,
)
from qpda_partlist_review.reports import (
    ADVERSARY_FILE,
    REPORT_FILE,
    Review,
    ReviewedComponent,
    check_adversary_complete,
    check_complete,
    load_adversary,
    load_review,
)
from qpda_partlist_review.rounds import ROUND, load_round, record_pins
from qpda_partlist_review.runinfo import RUN_INFO_FILE, RunInfo, model_slug, write_run_info
from qpda_partlist_review.sessions import claude_project_name, codex_session_cwd, gemini_usage
from qpda_partlist_review.tools import load_tool

type Harness = Literal["claude-code", "pi", "codex", "gemini"]
"""Supported harnesses."""

HARNESSES: tuple[Harness, ...] = ("claude-code", "pi", "codex", "gemini")
"""Supported harnesses, for command-line choices."""

REVIEWS_DIR = "reviews"
"""Folder of committed runs, relative to the repository root."""

HARNESS_LOG = "harness.log"
_DRAFT_CONTEXT = ".qpdac-draft.json"

#: Tools a Claude Code run may use without asking: reading, writing inside the run directory,
#: and inspecting the read-only copy of the tool. Everything else is denied, so the reviewed
#: tool's code is never installed or run, and nothing is fetched from the network.
CLAUDE_ALLOWED_TOOLS = (
    "Read",
    "Glob",
    "Grep",
    "Write",
    "Edit",
    "Bash(mkdir *)",
    "Bash(ls *)",
    "Bash(cat *)",
    "Bash(nl *)",
    "Bash(head *)",
    "Bash(tail *)",
    "Bash(sed *)",
    "Bash(grep *)",
    "Bash(rg *)",
    "Bash(find *)",
    "Bash(wc *)",
    "Bash(qpdac check-draft)",
)
"""File receiving the harness's standard output, in the run directory."""

PI_SESSION_DIR = "session"
"""Folder of pi's session file, relative to the run directory."""

CODEX_SESSIONS_DIR = Path(".codex") / "sessions"
"""Folder of Codex's session files, relative to the Codex home."""

type RLibsUser = Callable[[], str | None]
"""Function returning the user's R library folder, or None if it is unknown."""

type ProgramVersion = Callable[[str], str | None]
"""Function returning the version of an installed program, or None if it is unknown."""

VERSION_PATTERN = re.compile(r"\d+(?:\.\d+)+(?:[-+][0-9A-Za-z.-]+)?")
"""A version-looking token, such as ``2.1.339`` or ``0.174.0``."""


@dataclass(frozen=True)
class RunRequest:
    """One review, adversary review or independent feature scan for :func:`run`.

    Attributes:
        tool: Tool id.
        run_id: Run id: the sections reviewed, from ``config/runs.tsv``.
        harness: "claude-code", "pi", "codex" or "gemini".
        model: Model id; for pi ``<provider>/<model id>``.
        kind: "review" or "adversary".
        scan_set: For a feature scan, the comparison whose catalogue and prompt to use.
        report: For adversary runs, the checked ``report.md``, with its ``prompt.md`` and
            ``session.jsonl`` next to it.
        workdir_base: Folder for the run directory; defaults to the system temporary folder.
        pi_agent_dir: pi's agent folder; defaults to ``$PI_CODING_AGENT_DIR`` or
            ``~/.pi/agent``.
        codex_home: Folder Codex runs with as its home directory; defaults to
            ``$QPDA_CODEX_HOME`` or ``~/.config/qpda/codex-home``.
        execute: Whether to execute the harness; if false, only prepare the run directory.
        timeout_s: Seconds after which a running harness is stopped and the run fails; None
            for no limit.
        effort: Claude Code only: effort level, one of ``EFFORTS``; None for the default.
        force: Replace a run whose session is already saved. Sessions are kept out of git, so
            without this a run refuses a destination holding ``session.jsonl``.
    """

    tool: str
    run_id: str
    harness: Harness
    model: str
    kind: PromptKind = "review"
    report: Path | None = None
    workdir_base: Path | None = None
    pi_agent_dir: Path | None = None
    codex_home: Path | None = None
    execute: bool = True
    timeout_s: float | None = None
    effort: str | None = None
    force: bool = False
    scan_set: str | None = None


@dataclass(frozen=True)
class _PreparedRun:
    """A run whose harness has finished, as :func:`_collect` picks up its outputs."""

    clones: tuple[Clone, ...]
    checked: tuple[Review, bool] | FeatureCheck | None
    run_dir: Path
    destination: Path
    codex_home: Path
    pi_agent_dir: Path
    started: float
    scan: Scan | None


@dataclass(frozen=True)
class RunResult:
    """What :func:`run` did.

    Attributes:
        run_dir: The fresh run directory.
        command: The harness command, run with the run directory as working directory.
        destination: Folder under ``reviews/`` holding the redacted report and session; None
            when the command was not executed.
    """

    run_dir: Path
    command: tuple[str, ...]
    destination: Path | None


def parse_harness(value: str) -> Harness:
    """Return ``value`` as a harness name.

    Raises:
        QpdaError: If the harness is not supported.
    """
    for harness in HARNESSES:
        if value == harness:
            return harness
    msg = f"unknown harness {value!r}; expected one of {', '.join(HARNESSES)}"
    raise QpdaError(msg)


def run_label(harness: Harness, model: str) -> str:
    """Return the folder name of a run: ``<harness>-<model slug>``."""
    return f"{harness}-{model_slug(model)}"


EFFORTS = ("low", "medium", "high", "xhigh", "max")
"""Effort levels Claude Code accepts."""


def claude_command(model: str, prompt: str, effort: str | None = None) -> list[str]:
    """Return the Claude Code command for one run.

    Args:
        model: Claude model id or alias.
        prompt: The rendered prompt.
        effort: Effort level, one of ``EFFORTS``; None for the harness's default.

    ``--setting-sources project,local`` leaves out the user's settings, CLAUDE.md, skills,
    hooks and plugins while keeping the subscription login; the run directory is fresh, so
    there are no project files either. ``--strict-mcp-config`` without a config loads no MCP
    server, and the system-prompt snapshot records the full context in the session.
    ``--permission-mode acceptEdits`` with ``CLAUDE_ALLOWED_TOOLS`` lets the unattended run
    read the code and write its report; any other tool call is denied. The prompt carries the
    skill, so no plugin is loaded.
    """
    return [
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
        model,
        *(["--effort", effort] if effort else []),
        "--output-format",
        "stream-json",
        "--verbose",
        prompt,
    ]


def pi_command(agent_dir: Path, run_dir: Path, model: str, prompt: str) -> list[str]:
    """Return the pi command for one run; the prompt carries the skill, so none is loaded.

    Args:
        agent_dir: pi's agent directory (settings and credentials).
        run_dir: The run directory; the session is written to its ``session/`` folder.
        model: Model as ``<provider>/<model id>``.
        prompt: The rendered prompt.

    Raises:
        QpdaError: If ``model`` has no provider part.
    """
    if "/" not in model:
        msg = f"pi model {model!r} must be given as <provider>/<model id>"
        raise QpdaError(msg)
    return [
        "pi",
        "-p",
        "--no-context-files",
        "--no-skills",
        "--no-extensions",
        "--no-mcp",
        "--no-prompt-templates",
        "--agent-dir",
        str(agent_dir),
        "--session-dir",
        str(run_dir / PI_SESSION_DIR),
        "--model",
        model,
        prompt,
    ]


def gemini_command(model: str, prompt: str) -> list[str]:
    """Run Antigravity with the selected model and stream its session to stdout."""
    return ["agy", "--model", model, "-p", prompt, "--output-format", "stream-json"]


def codex_command(model: str, prompt: str) -> list[str]:
    """Return the Codex command for one run.

    Args:
        model: OpenAI model id.
        prompt: The rendered prompt.

    ``--ignore-user-config`` leaves out the user's ``config.toml``; the user's ``AGENTS.md``
    and skills are kept out by running Codex with a separate home directory (see
    :func:`codex_environment`). The sandbox lets the run write inside the run directory, without
    network; ``approval_policy="never"`` keeps the unattended run from stopping for approvals.
    """
    return [
        "codex",
        "exec",
        "--ignore-user-config",
        "--skip-git-repo-check",
        "-s",
        "workspace-write",
        "-c",
        'approval_policy="never"',
        "-m",
        model,
        "--json",
        prompt,
    ]


def claude_config_dir() -> Path:
    """Return Claude Code's configuration folder: ``$CLAUDE_CONFIG_DIR`` or ``~/.claude``."""
    configured = os.environ.get("CLAUDE_CONFIG_DIR")
    return Path(configured) if configured else Path.home() / ".claude"


def pi_agent_dir_default() -> Path:
    """Return pi's agent folder: ``$PI_CODING_AGENT_DIR`` or ``~/.pi/agent``."""
    configured = os.environ.get("PI_CODING_AGENT_DIR")
    return Path(configured) if configured else Path.home() / ".pi" / "agent"


def codex_home_default() -> Path:
    """Return the Codex home: ``$QPDA_CODEX_HOME`` or ``~/.config/qpda/codex-home``.

    The folder holds only ``.codex/auth.json``, a link to the user's Codex login, so that a
    run sees none of the user's instructions, skills or configuration.
    """
    configured = os.environ.get("QPDA_CODEX_HOME")
    return Path(configured) if configured else Path.home() / ".config" / "qpda" / "codex-home"


def real_r_libs_user() -> str | None:
    """Return the user's R library folder, expanded with the real home directory.

    Asks ``Rscript --vanilla`` in the current environment.

    Returns:
        The folder, or None if Rscript is not on PATH, fails, or prints nothing.
    """
    command = ["Rscript", "--vanilla", "-e", 'cat(path.expand(Sys.getenv("R_LIBS_USER")))']
    try:
        completed = subprocess.run(  # noqa: S603 (argument list, no shell)
            command, stdin=subprocess.DEVNULL, capture_output=True, text=True, check=False
        )
    except FileNotFoundError:
        return None
    value = completed.stdout.strip()
    return value if completed.returncode == 0 and value else None


def version_token(output: str) -> str | None:
    """Return the first version-looking token of a ``--version`` output, or None."""
    match = VERSION_PATTERN.search(output)
    return match.group(0) if match else None


def program_version(program: str) -> str | None:
    """Return the version ``<program> --version`` prints, such as ``0.174.0``.

    Returns:
        The first version-looking token on standard output, else on standard error; None if
        the program is not on PATH or prints no version.
    """
    try:
        completed = subprocess.run(  # noqa: S603 (argument list, no shell)
            [program, "--version"],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            check=False,
        )
    except FileNotFoundError:
        return None
    return version_token(completed.stdout) or version_token(completed.stderr)


def repository_state(root: Path) -> tuple[str | None, bool | None]:
    """Return the commit of the repository at ``root`` and whether it has uncommitted changes.

    Returns:
        ``(None, None)`` if ``root`` is not a git repository or git is not on PATH.
    """
    try:
        head = subprocess.run(  # noqa: S603 (argument list, no shell)
            ["git", "-C", str(root), "rev-parse", "HEAD"],  # noqa: S607 (argument list, no shell)
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            check=False,
        )
        status = subprocess.run(  # noqa: S603 (argument list, no shell)
            ["git", "-C", str(root), "status", "--porcelain", "--untracked-files=no"],  # noqa: S607 (argument list, no shell)
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            check=False,
        )
    except FileNotFoundError:
        return None, None
    if head.returncode != 0 or status.returncode != 0:
        return None, None
    return head.stdout.strip(), bool(status.stdout.strip())


def harness_usage(harness: Harness, log: Path) -> tuple[float | None, dict[str, object] | None]:
    """Return the cost in USD and the token usage a harness printed to its log.

    Claude Code: ``total_cost_usd`` and ``usage`` of the last stream-json ``result`` event.
    Gemini: usage from the successful Antigravity result. Codex: usage of the last
    ``turn.completed`` event. pi: neither.

    Args:
        harness: The harness that wrote the log.
        log: The harness's standard output, ``harness.log``.

    Returns:
        The cost and the usage; each None when not reported.
    """
    if harness == "pi":
        return None, None
    if harness == "gemini":
        return None, gemini_usage(log)
    wanted = "result" if harness == "claude-code" else "turn.completed"
    event: dict[str, object] = {}
    for line in log.read_text(encoding="utf-8", errors="replace").splitlines():
        record = _json_object(line)
        if record is not None and record.get("type") == wanted:
            event = record
    cost = event.get("total_cost_usd")
    if isinstance(cost, bool) or not isinstance(cost, int | float):
        cost = None
    return (None if cost is None else float(cost)), as_mapping(event.get("usage"))


def _json_object(line: str) -> dict[str, object] | None:
    try:
        value: object = json.loads(line)
    except ValueError:
        return None
    return as_mapping(value)


def codex_environment(codex_home: Path, r_libs_user: str | None) -> dict[str, str]:
    """Return the environment of a Codex run: the current one, with Codex's home replaced.

    ``HOME`` becomes ``codex_home`` and ``CODEX_HOME`` is removed, so Codex reads only
    ``<codex_home>/.codex``. So that the reviewed tool's tests still find the user's R
    packages and uv cache, ``R_LIBS_USER`` is set to ``r_libs_user`` (unless None) and
    ``UV_CACHE_DIR`` to ``~/.cache/uv`` of the real home unless already set. ``PATH`` is kept.

    Args:
        codex_home: The Codex home.
        r_libs_user: The user's R library folder, from :func:`real_r_libs_user`.
    """
    environment = dict(os.environ)
    environment.pop("CODEX_HOME", None)
    environment.setdefault("UV_CACHE_DIR", str(Path.home() / ".cache" / "uv"))
    environment["HOME"] = str(codex_home)
    if r_libs_user is not None:
        environment["R_LIBS_USER"] = r_libs_user
    return environment


def find_claude_session(run_dir: Path, claude_dir: Path) -> Path:
    """Return the newest Claude Code session file of a run.

    Claude Code stores sessions in ``<claude_dir>/projects/<escaped cwd>/``. The working
    directory may be recorded as given or resolved (on macOS ``/var`` is ``/private/var``),
    so both folders are searched.

    Raises:
        QpdaError: If no session file exists.
    """
    projects = claude_dir / "projects"
    candidates = [
        session
        for cwd in dict.fromkeys((run_dir, run_dir.resolve()))
        for session in (projects / claude_project_name(cwd)).glob("*.jsonl")
    ]
    if not candidates:
        msg = f"no Claude Code session for {run_dir} in {projects}"
        raise QpdaError(msg)
    return max(candidates, key=lambda path: path.stat().st_mtime)


def find_pi_session(run_dir: Path) -> Path:
    """Return the newest pi session file under the run's ``session/`` folder.

    Raises:
        QpdaError: If no session file exists.
    """
    candidates = list((run_dir / PI_SESSION_DIR).rglob("*.jsonl"))
    if not candidates:
        msg = f"no pi session in {run_dir / PI_SESSION_DIR}"
        raise QpdaError(msg)
    return max(candidates, key=lambda path: path.stat().st_mtime)


def find_codex_session(codex_home: Path, since: float, run_dir: Path) -> Path:
    """Return the newest Codex session file a run wrote.

    Codex stores sessions as ``<codex_home>/.codex/sessions/YYYY/MM/DD/rollout-*.jsonl``, all
    runs together. A run's session is the one that records the run directory as its working
    directory, which keeps runs in parallel apart.

    Args:
        codex_home: The Codex home the run used.
        since: Start of the run, in seconds since the epoch; compared with the modification
            time to the whole second.
        run_dir: The run directory, matched as given and resolved.

    Raises:
        QpdaError: If no session file of this run directory was written since then.
    """
    sessions = codex_home / CODEX_SESSIONS_DIR
    start = math.floor(since)
    directories = {str(run_dir), str(run_dir.resolve())}
    candidates = [
        path
        for path in sessions.rglob("rollout-*.jsonl")
        if path.stat().st_mtime >= start and codex_session_cwd(path) in directories
    ]
    if not candidates:
        msg = f"no Codex session for {run_dir} in {sessions} since the run started"
        raise QpdaError(msg)
    return max(candidates, key=lambda path: path.stat().st_mtime)


def _run_sources(root: Path, request: RunRequest, report: Path | None) -> tuple[Clone, ...]:
    """Check the primary again before executing a dependent job and use the frozen commits."""
    book = load_partlist(root)
    run_spec = book.run(request.run_id)
    entry = load_tool(root, request.tool, book=book)
    manifest = load_round(root)
    if report and request.execute and (root / ROUND).is_file():
        folder = root / REVIEWS_DIR / request.tool / request.run_id / report.parent.name
        if (folder / REPORT_FILE).resolve() != report:
            msg = "Check the primary report from this round"
            raise QpdaError(msg)
        Evidence(root, book, manifest, []).primary(folder, entry, run_spec)
    return clone_tool(
        root, request.tool, entry.components_for(run_spec), commits=manifest.commits()
    )


def _destination(
    root: Path, request: RunRequest, label: str, scan: Scan | None
) -> tuple[Path, Path | None]:
    tool, run_id, report = request.tool, request.run_id, request.report
    if scan:
        if report or request.kind != "review":
            msg = "A feature scan cannot check a standards report"
            raise QpdaError(msg)
        return root / scan.folder / label, None
    run_dir_of_tool = root / REVIEWS_DIR / tool / run_id
    if request.kind == "review":
        if report is not None:
            msg = "a review run takes no report; --report is for adversary runs"
            raise QpdaError(msg)
        destination = run_dir_of_tool / label
    else:
        if report is None:
            msg = "an adversary run needs the checked report (--report)"
            raise QpdaError(msg)
        report = report.resolve()
        destination = run_dir_of_tool / report.parent.name / "adversary" / label
    return destination, report


def _prepare_inputs(
    root: Path, request: RunRequest
) -> tuple[
    Scan | None, tuple[Review, bool] | FeatureCheck | None, tuple[Clone, ...], str, Path, Path
]:
    """Stage pinned sources and the task in a fresh, private directory."""
    tool, run_id = request.tool, request.run_id
    label = run_label(request.harness, request.model)
    scan = scan_task(root, request.scan_set, tool) if request.scan_set else None
    check = None
    if scan and request.kind == "adversary" and request.report:
        report = request.report.resolve()
        check = resolve_check(root, scan, report, label)
        destination = root / check.folder
    else:
        destination, report = _destination(root, request, label, scan)
    marker = RUN_INFO_FILE if scan else SESSION_FILE
    if request.execute and not request.force and (destination / marker).is_file():
        msg = (
            f"{destination} holds a session, which git does not keep; archive the round with "
            "`qpdac snapshot`, then pass --force to replace it"
        )
        raise QpdaError(msg)
    if scan:
        commits = {(c.repository, c.version): c.commit for c in scan.pins}
        clones = clone_tool(root, tool, scan.entry.components, commits=commits)
        prompt = scan.prompt
    else:
        clones = _run_sources(root, request, report)
        prompt = render_prompt(
            root, request.kind, tool, run_id, None if report is None else report.parent
        )
    checked = check or (_checked_review(root, report) if report else None)
    base = Path(tempfile.gettempdir()) if request.workdir_base is None else request.workdir_base
    run_dir = base / f"qpda-run-{uuid.uuid4().hex}"
    run_dir.mkdir(parents=True)
    copy_sources(root, tool, clones, run_dir)
    _prepare_draft(run_dir, root, request, clones, report)
    if check and scan:
        structural = check.structure(root, run_dir / "src")
        prompt = check.prompt(structural)
        (run_dir / STRUCTURAL).write_text(structural, encoding="utf-8")
        (run_dir / "claims.jsonl").write_text(
            "".join(json.dumps({"claim": k, **v}) + "\n" for k, v in check.claims.items()),
            encoding="utf-8",
        )
        (run_dir / "scan.md").write_text(scan.prompt, encoding="utf-8")
    return scan, checked, clones, prompt, run_dir, destination


def run(
    root: Path,
    request: RunRequest,
    *,
    r_libs_user: RLibsUser = real_r_libs_user,
    harness_version: ProgramVersion = program_version,
) -> RunResult:
    """Run one review or adversary review in a fresh directory.

    The run's components are cloned first where ``clones/<tool>/`` lacks them at their pins
    (see :func:`~qpda_partlist_review.clones.clone_tool`), then the prompt is rendered (see
    :func:`~qpda_partlist_review.prompts.render_prompt`); the run directory gets read-only
    copies of the components in ``src/``. After the harness finishes, the report and the
    harness's session file are validated, redacted and copied to
    ``reviews/<tool>/<run>/<harness>-<model slug>/`` (adversary runs: below the checked run's
    folder, in ``adversary/<harness>-<model slug>/``), with the prompt in ``prompt.md`` and
    ``run.json`` (see :class:`~qpda_partlist_review.runinfo.RunInfo`).

    Args:
        root: Repository root.
        request: The review to run.
        r_libs_user: Codex runs: function returning the user's R library folder, passed on
            as ``R_LIBS_USER``.
        harness_version: Function returning the version of the harness program, recorded in
            ``run.json``.

    Returns:
        The run directory, the command, and the destination folder if executed.

    Raises:
        QpdaError: If inputs are missing or invalid, the destination holds a session and
            ``force`` is false, the harness fails or exceeds the time limit, or it writes no
            valid and complete report.
    """
    tool, run_id, harness, model = request.tool, request.run_id, request.harness, request.model
    effort = request.effort
    if effort is not None and (harness != "claude-code" or effort not in EFFORTS):
        msg = (
            f"effort {effort!r} with {harness}: effort is one of {', '.join(EFFORTS)}, "
            "for claude-code only"
        )
        raise QpdaError(msg)
    scan, checked, clones, prompt, run_dir, destination = _prepare_inputs(root, request)
    agent_dir = pi_agent_dir_default() if request.pi_agent_dir is None else request.pi_agent_dir
    home = codex_home_default() if request.codex_home is None else request.codex_home
    command = _command(harness, model, prompt, run_dir, agent_dir, effort)
    if isinstance(checked, FeatureCheck):
        command[1:1] = ["--no-builtin-tools", "-e", str((root / EXTENSION).resolve())]
    if not request.execute:
        return RunResult(run_dir=run_dir, command=tuple(command), destination=None)
    if not scan:
        record_pins(root, {f"{tool}/{run_id}": clones})
    environment = codex_environment(home, r_libs_user()) if harness == "codex" else dict(os.environ)
    version = harness_version(command[0])
    skill_commit, skill_dirty = repository_state(root)
    started = time.time()
    _execute(command, run_dir, environment, request.timeout_s)
    duration = time.time() - started
    # Parse the terminal event before copying a failed session into the round.
    cost, tokens = harness_usage(harness, run_dir / HARNESS_LOG)
    _collect(
        root,
        request,
        _PreparedRun(clones, checked, run_dir, destination, home, agent_dir, started, scan),
    )
    (destination / PROMPT_FILE).write_text(prompt, encoding="utf-8")
    info = RunInfo(
        harness=harness,
        harness_version=version,
        model=model,
        started=dt.datetime.fromtimestamp(started, dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        duration_s=round(duration, 1),
        cost_usd=cost,
        tokens=tokens,
        prompt_check="passed" if check_prompt(destination).passed else "failed",
        skill_commit=skill_commit,
        skill_dirty=skill_dirty,
        effort=effort,
        standards_only=not scan
        and not (isinstance(checked, tuple) and checked[0].feature_labels_to_check()),
    )
    if scan and info.prompt_check != "passed":
        msg = "Feature scan session does not match the rendered prompt"
        raise QpdaError(msg)
    if isinstance(checked, FeatureCheck):
        shutil.copyfile(run_dir / STRUCTURAL, destination / STRUCTURAL)
        validate_check(destination / ADVERSARY_FILE, clones, checked.claims, run_dir / "src")
    write_run_info(destination / RUN_INFO_FILE, info)
    return RunResult(run_dir=run_dir, command=tuple(command), destination=destination)


def _command(
    harness: Harness, model: str, prompt: str, run_dir: Path, agent_dir: Path, effort: str | None
) -> list[str]:
    if harness == "claude-code":
        return claude_command(model, prompt, effort)
    if harness == "pi":
        return pi_command(agent_dir, run_dir, model, prompt)
    if harness == "gemini":
        return gemini_command(model, prompt)
    return codex_command(model, prompt)


def _checked_review(root: Path, report: Path) -> tuple[Review, bool]:
    """Return the checked review and whether its own prompt check passed."""
    return load_review(report, load_partlist(root)), check_prompt(report.parent).passed


def _execute(
    command: list[str], run_dir: Path, environment: dict[str, str], timeout_s: float | None
) -> None:
    # A runner invoked by its absolute path may be outside an activated environment.
    scripts = Path(sys.executable).parent
    if shutil.which("qpdac") != str(scripts / "qpdac"):
        environment["PATH"] = os.pathsep.join([str(scripts), *os.get_exec_path(environment)])
    log = run_dir / HARNESS_LOG
    try:
        with log.open("wb") as stdout:
            if command[0] == "agy":
                # agy reports a user_input step without the text. Record the actual argv
                # at dispatch, explicitly distinguished from the events agy emits.
                header = {
                    "type": "qpdac_input",
                    "harness": "gemini",
                    "model": command[command.index("--model") + 1],
                    "prompt": command[command.index("-p") + 1],
                }
                stdout.write((json.dumps(header) + "\n").encode())
                stdout.flush()
            completed = subprocess.run(  # noqa: S603 (argument list, no shell)
                command,
                cwd=run_dir,
                stdin=subprocess.DEVNULL,
                stdout=stdout,
                env=environment,
                timeout=timeout_s,
                check=False,
            )
    except FileNotFoundError as error:
        msg = f"{command[0]}: not found on PATH"
        raise QpdaError(msg) from error
    except subprocess.TimeoutExpired as error:
        msg = f"{command[0]} stopped after {timeout_s:g} s; see {log}"
        raise QpdaError(msg) from error
    if completed.returncode != 0:
        msg = f"{command[0]} exited with status {completed.returncode}; see {log}"
        raise QpdaError(msg)


def _check_reported_run(
    produced: Path, reported: tuple[str, str], requested: tuple[str, str]
) -> None:
    if reported != requested:
        msg = f"{produced}: reports on {'/'.join(reported)}, not {'/'.join(requested)}"
        raise QpdaError(msg)


def _prepare_draft(
    run_dir: Path, root: Path, request: RunRequest, clones: tuple[Clone, ...], report: Path | None
) -> None:
    """Give the offline checker the task coordinates, without any harness configuration."""
    context = {
        "root": str(root.resolve()),
        "tool": request.tool,
        "run_id": request.run_id,
        "scan_set": request.scan_set,
        "report": str(report) if report else None,
        "clones": [asdict(c) for c in clones],
    }
    path = run_dir / _DRAFT_CONTEXT
    path.write_text(json.dumps(context), encoding="utf-8")
    path.chmod(0o400)


def check_draft(run_dir: Path) -> Path:
    """Check the current draft without collecting evidence or changing the run."""
    path = run_dir / _DRAFT_CONTEXT
    if not path.is_file():
        msg = "Run qpdac check-draft in the original QPDAC run directory"
        raise QpdaError(msg)
    data = mapping(json.loads(path.read_text(encoding="utf-8")), path.name)
    root = Path(text(data, "root", path.name))
    tool = text(data, "tool", path.name)
    run_id = text(data, "run_id", path.name)
    scan_set = optional_text(data, "scan_set", path.name)
    report = optional_text(data, "report", path.name)
    scan = scan_task(root, scan_set, tool) if scan_set else None
    checked = (
        resolve_check(root, scan, Path(report), configured_checker(root))
        if scan and report
        else _checked_review(root, Path(report))
        if report
        else None
    )
    clones = tuple(
        Clone(
            text(pin, "name", where),
            text(pin, "repository", where),
            text(pin, "version", where),
            text(pin, "commit", where),
        )
        for pin, where in mappings(data, "clones", path.name)
    )
    draft = _validate_output(root, run_dir, tool, run_id, clones, checked, scan)
    if scan is None:
        check_report_citations(draft, clones, run_dir / "src")
    return draft


def _validate_output(
    root: Path,
    run_dir: Path,
    tool: str,
    run_id: str,
    clones: tuple[Clone, ...],
    checked: tuple[Review, bool] | FeatureCheck | None,
    scan: Scan | None,
) -> Path:
    """Run the same checks on the agent's draft and on the final submission."""
    name = ADVERSARY_FILE if checked else FEATURES_FILE if scan else REPORT_FILE
    produced = run_dir / name
    if produced.is_symlink() or not produced.is_file():
        msg = f"{run_dir}: the harness wrote no {name}; see {run_dir / HARNESS_LOG}"
        raise QpdaError(msg)
    partlist = load_partlist(root)
    if isinstance(checked, FeatureCheck):
        validate_check(produced, clones, checked.claims, run_dir / "src")
    elif scan:
        validate_scan(scan, produced, run_dir / "src")
    elif checked is None:
        review = load_review(produced, partlist)
        _check_reported_run(produced, (review.tool, review.run), (tool, run_id))
        pins = tuple(ReviewedComponent(c.name, c.repository, c.version, c.commit) for c in clones)
        check_complete(review, partlist.run(run_id), pins, str(produced), legacy_features=False)
    else:
        adversary = load_adversary(produced, partlist)
        _check_reported_run(produced, (adversary.tool, adversary.run), (tool, run_id))
        check_adversary_complete(adversary, *checked, str(produced))
    return produced


def _collect(root: Path, request: RunRequest, prepared: _PreparedRun) -> None:
    harness = request.harness
    run_dir, destination = prepared.run_dir, prepared.destination
    # The in-session checker is advisory. Never trust its context or an earlier pass here.
    produced = _validate_output(
        root,
        run_dir,
        request.tool,
        request.run_id,
        prepared.clones,
        prepared.checked,
        prepared.scan,
    )
    name = produced.name
    replacements = default_replacements(run_dir, repository=root)
    if harness == "claude-code":
        session = find_claude_session(run_dir, claude_config_dir())
    elif harness == "pi":
        session = find_pi_session(run_dir)
    elif harness == "gemini":
        session = run_dir / HARNESS_LOG
    else:
        session = find_codex_session(prepared.codex_home, prepared.started, run_dir)
        replacements |= codex_replacements(session, prepared.codex_home)
    destination.mkdir(parents=True, exist_ok=True)
    for source, target in ((produced, destination / name), (session, destination / SESSION_FILE)):
        shutil.copyfile(source, target)
        redact_file(target, replacements)
    # Every run can meet a local model's host: a pi run in its errors, an adversary run in the
    # reviewed session it reads. pi sessions first lose printed provider settings, which are
    # found by their endpoints, so the host replacement comes last there.
    endpoints = pi_endpoint_replacements(prepared.pi_agent_dir)
    redact_file(destination / name, endpoints)
    if harness == "pi":
        redact_pi_settings(destination / SESSION_FILE, endpoints)
    else:
        redact_file(destination / SESSION_FILE, endpoints)
