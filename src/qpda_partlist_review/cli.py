"""The ``qpdac`` command line."""

from __future__ import annotations

import os
import re
import shlex
import shutil
import sys
from pathlib import Path
from subprocess import CalledProcessError
from subprocess import run as run_process
from typing import TYPE_CHECKING, Annotated, Literal

from cyclopts import App, Parameter
from loguru import logger

from qpda_partlist_review.api import (
    PUBLISHED_SITE,
    SNAPSHOT_DIR,
    VIEW_PORT,
    Component,
    Harness,
    PromptKind,
    QpdaError,
    Reviewer,
    RunRequest,
    check_prompt,
    clone_tool,
    default_replacements,
    deploy,
    find_root,
    load_registry,
    load_round,
    load_tool,
    prepare_round,
    primary_config,
    primary_workspace,
    profile_tool,
    publish_site,
    redact_file,
    render_prompt,
    run,
    serve,
    stage_site,
    sync,
    sync_round,
    write_export,
    write_prompts,
    write_review_zip,
    write_snapshot,
)

if TYPE_CHECKING:
    from collections.abc import Sequence

    from loguru import Record

app = App(
    name="qpdac",
    help="Run-by-run review of QPDA tools: prompts, runs, checks, comparison.",
    parse_mode="strict",
    default_parameter=Parameter(negative=False),
    version_flags=(),
)

SetOption = Annotated[str | None, Parameter(name="--set")]
RepositoryRoot = Annotated[Path, Parameter(parse=False)]


@app.command(name="render-prompt")
def _render_prompt(
    tool: str,
    run_id: str,
    /,
    *,
    kind: PromptKind = "review",
    report: Path | None = None,
    root: RepositoryRoot,
) -> int:
    """Print the prompt of one run.

    Args:
        tool: Tool id.
        run_id: Run id from config/runs.tsv.
        kind: Prompt to render.
        report: The checked report.md for an adversary prompt.
        root: Repository root: ``--root`` or the nearest checkout.
    """
    reviewed = None if report is None else report.resolve().parent
    sys.stdout.write(render_prompt(root, kind, tool, run_id, reviewed))
    return 0


@app.command(name="clone")
def _clone(*tools: str, set_id: SetOption = None, root: RepositoryRoot) -> int:
    """Check out each component of the tools at its pinned version, once.

    Args:
        tools: Tool ids. Defaults to the selected comparison.
        set_id: Comparison id or all.
        root: Repository root: ``--root`` or the nearest checkout.
    """
    components: dict[str, dict[str, Component]] = {}
    if tools and set_id is None:
        for tool in tools:
            components[tool] = {c.name: c for c in load_tool(root, tool).components}
    else:
        for entry, run in load_registry(root).select(set_id):
            if not tools or entry.tool in tools:
                components.setdefault(entry.tool, {}).update(
                    (c.name, c) for c in entry.components_for(run)
                )
        if missing := set(tools) - components.keys():
            msg = f"Tools outside the selected set: {sorted(missing)}"
            raise QpdaError(msg)
    commits = load_round(root).commits()
    for tool, chosen in components.items():
        for clone in clone_tool(root, tool, tuple(chosen.values()), commits=commits):
            print(f"{tool}/{clone.name}: {clone.repository} at {clone.version}, {clone.commit}")
    return 0


@app.command(name="prompts")
def _prompts(
    *, set_id: SetOption = None, out: Path = Path("build/prompts"), root: RepositoryRoot
) -> int:
    """Write the review prompt of every tool and run in the comparison.

    Args:
        out: Folder for the prompts.
        set_id: Comparison id or all.
        root: Repository root: ``--root`` or the nearest checkout.
    """
    for path in write_prompts(root, root / out, set_id):
        print(path.relative_to(root))
    return 0


@app.command(name="prepare-round")
def _prepare_round(*labels: str, root: RepositoryRoot) -> int:
    """Record pins and intended primary labels, defaulting to all configured reviewers."""
    prepare_round(root, labels)
    return 0


@app.command(name="sync-round")
def _sync_round(target: str, /, *, root: RepositoryRoot) -> int:
    """Merge compatible manifests and sync new review files both ways with a round folder."""
    sync_round(root, target)
    return 0


def _gemini_model_id(value: str, where: str) -> str:
    """Check an Antigravity model ID before passing it to the grid."""
    if not re.fullmatch(r"gemini-[a-z0-9.-]+", value):
        msg = f"{where}: choose a Gemini model ID from 'agy models'."
        raise QpdaError(msg)
    return value


@app.command(name="gemini")
def _gemini(
    *,
    set_id: Annotated[Literal["qpda", "data_import"], Parameter(name="--set")] = "qpda",
    model: str | None = None,
    out: Path | None = None,
    dry_run: bool = False,
    root: RepositoryRoot,
) -> int:
    """Run a complete primary review round with Google Antigravity CLI (agy).

    Args:
        set_id: Comparison set to review.
        model: Override the new round model in config/gemini.yaml.
        out: Round folder. Defaults to gemini-qpda or gemini-data_import beside the checkout.
        dry_run: Show the full scope without cloning tools or calling Gemini.
        root: Repository root: ``--root`` or the nearest checkout.
    """
    folder = root.parent / f"gemini-{set_id}" if out is None else out.resolve()
    settings = primary_config(root, folder, "gemini", model)
    jobs = load_registry(root).select(set_id)
    selected = settings.model
    if selected is not None:
        _gemini_model_id(selected, "--model" if model is not None else "config/gemini.yaml")
    print(
        f"config/gemini.yaml | model: {selected or 'ask'} | "
        f"timeout: {settings.timeout_min} min per review",
        flush=True,
    )
    try:
        if selected is None and not dry_run:
            run_process(["agy", "models"], check=True)  # noqa: S607 (fixed CLI on PATH)
            selected = _gemini_model_id(
                input("Enter a Gemini model ID from the list above: ").strip(), "Model"
            )
        reviewer = Reviewer("gemini", selected or "ask")
        with primary_workspace(
            root, folder, reviewer, settings.timeout_min, dry_run=dry_run
        ) as work:
            code = _run_grid(work, "review", set_id, dry_run=dry_run, jobs=1, harnesses=None)
            if code:
                logger.error("Grid stopped. See {} for job logs.", folder / "logs")
                return code
            if dry_run:
                print(f"{len(jobs)} reviews on {len({entry.tool for entry, _ in jobs})} tools")
            else:
                archive = write_review_zip(work, set_id, reviewer.label, folder)
                print(f"Review round complete. Share {archive}")
    except (OSError, CalledProcessError, EOFError) as exc:
        msg = f"Check Antigravity CLI (agy) and the output folder: {exc}"
        raise QpdaError(msg) from exc
    return 0


@app.command(name="grid")
def _grid(
    stage: Literal["review", "adversary", "profile", "all"],
    /,
    *,
    set_id: SetOption = None,
    dry_run: bool = False,
    root: RepositoryRoot,
) -> int:
    """Run a stage of the full Snakemake review grid.

    Args:
        stage: Stage at which to stop, or all to build the full grid and site.
        set_id: Comparison id or all. The site always includes every set.
        dry_run: List jobs without running them.
        root: Repository root: ``--root`` or the nearest checkout.
    """
    if set_id:
        load_registry(root).select(set_id)
    return _run_grid(
        root, stage, set_id, dry_run=dry_run, jobs=6, harnesses=os.environ.get("HARNESSES")
    )


def _run_grid(
    root: Path, stage: str, set_id: str | None, *, dry_run: bool, jobs: int, harnesses: str | None
) -> int:
    """Run the requested stage of the shared Snakemake workflow."""
    target = "all" if stage == "all" else f"selected_{stage}"
    command = [sys.executable, "-m", "snakemake", "-s", "workflow.smk", target, "--keep-going"]
    command.extend(["-j", "1" if dry_run or stage == "profile" else str(jobs)])
    if dry_run:
        command.append("--dry-run")
    command.extend(["--resources", "qwen=2", "deepseek=2", "codex=2"])
    settings: list[str] = []
    if harnesses:
        settings.append(f"harnesses={harnesses}")
    if set_id:
        settings.append(f"comparison_set={set_id}")
    if settings:
        command.extend(["--config", *settings])
    return run_process(command, cwd=root, check=False).returncode  # noqa: S603 (argument list, no shell)


@app.command(name="run")
def _run(  # noqa: PLR0913 (one parameter per `qpdac run` option)
    tool: str,
    run_id: str,
    /,
    *,
    harness: Harness,
    model: str,
    kind: PromptKind = "review",
    report: Path | None = None,
    workdir_base: Path | None = None,
    pi_agent_dir: Path | None = None,
    codex_home: Path | None = None,
    effort: str | None = None,
    timeout_min: float | None = None,
    dry_run: bool = False,
    force: bool = False,
    root: RepositoryRoot,
) -> int:
    """Run a review or adversary review in a fresh folder.

    Args:
        tool: Tool id.
        run_id: Run id from config/runs.tsv.
        harness: Review harness.
        model: Model id. For pi, use <provider>/<model id>.
        kind: Review to run.
        report: The checked report.md for an adversary run.
        workdir_base: Parent folder for the run directory.
        pi_agent_dir: pi agent folder. Defaults to ~/.pi/agent.
        codex_home: Codex home. Defaults to $QPDA_CODEX_HOME or ~/.config/qpda/codex-home.
        effort: Claude Code effort. One of low, medium, high, xhigh or max.
        timeout_min: Stop the harness after this many minutes.
        dry_run: Prepare the run directory without executing the review.
        force: Replace a saved run, session included.
        root: Repository root: ``--root`` or the nearest checkout.
    """
    request = RunRequest(
        tool,
        run_id,
        harness,
        model,
        kind=kind,
        report=report,
        workdir_base=workdir_base,
        pi_agent_dir=pi_agent_dir,
        codex_home=codex_home,
        execute=not dry_run,
        timeout_s=None if timeout_min is None else timeout_min * 60,
        effort=effort,
        force=force,
    )
    result = run(root, request)
    print(f"run directory: {result.run_dir}")
    print(f"command: {shlex.join(result.command)}")
    if result.destination is not None:
        print(f"copied to: {result.destination}")
    return 0


@app.command(name="check-prompt")
def _check_prompt(run_dir: Path, /) -> int:
    """Check a run's first message against prompt.md.

    Args:
        run_dir: Folder with report.md or adversary.md.
    """
    result = check_prompt(run_dir)
    sys.stdout.write(result.summary())
    return 0 if result.passed else 1


@app.command(name="snapshot")
def _snapshot(*, out: Path = SNAPSHOT_DIR, root: RepositoryRoot) -> int:
    """Write the review round, sessions and export included, as one zip.

    Args:
        out: Folder for the snapshot.
        root: Repository root: ``--root`` or the nearest checkout.
    """
    print(write_snapshot(root, root / out).relative_to(root))
    return 0


@app.command(name="redact")
def _redact(*paths: Annotated[Path, Parameter(required=True)], run_dir: Path) -> int:
    """Replace run and home paths in files, in place.

    Args:
        paths: Files to redact.
        run_dir: Run directory to replace.
    """
    replacements = default_replacements(run_dir)
    for path in paths:
        applied = redact_file(path, replacements)
        print(f"{path}: {len(applied)} replacements")
        for entry in applied:
            print(f"  {entry}")
    return 0


@app.command(name="profile")
def _profile(tool: str, /, *, root: RepositoryRoot) -> int:
    """Measure a tool's repository statistics and citations.

    Args:
        tool: Tool id.
        root: Repository root: ``--root`` or the nearest checkout.
    """
    print(profile_tool(root, tool))
    return 0


@app.command(name="export")
def _export(*, out: Path = Path("build/data"), root: RepositoryRoot) -> int:
    """Write the comparison as data to qpdac.json.

    Args:
        out: Folder for qpdac.json.
        root: Repository root: ``--root`` or the nearest checkout.
    """
    print(write_export(root, root / out))
    return 0


@app.command(name="site")
def _site(*, root: RepositoryRoot) -> int:
    """Stage the guides and report pages in docs/site-src/."""
    print(stage_site(root))
    return 0


@app.command(name="build-site")
def _build_site(*, root: RepositoryRoot) -> int:
    """Build the complete site in build/site/."""
    print(stage_site(root))
    result = run_process(
        [sys.executable, "-m", "zensical", "build", "--clean"], cwd=root / "docs", check=False
    )
    if result.returncode:
        return result.returncode
    site = root / PUBLISHED_SITE
    if site.is_dir():
        shutil.rmtree(site)
    print(publish_site(root, site))
    return 0


@app.command(name="publish")
def _publish(site: Path = PUBLISHED_SITE, /, *, root: RepositoryRoot) -> int:
    """Write the viewer, export, built guides, and round zips into a folder.

    Args:
        site: Empty destination folder.
        root: Repository root: ``--root`` or the nearest checkout.
    """
    print(publish_site(root, root / site))
    return 0


@app.command(name="view")
def _view(*, site: Path = PUBLISHED_SITE, port: int = VIEW_PORT, root: RepositoryRoot) -> int:
    """Serve the published site until interrupted.

    Args:
        site: Folder of the built site.
        port: Local HTTP port.
        root: Repository root: ``--root`` or the nearest checkout.
    """
    serve(root / site, port=port)
    return 0


@app.command(name="deploy")
def _deploy(*, target: str | None = None, root: RepositoryRoot) -> int:
    """Copy the published site in build/site/ to a web folder.

    Args:
        target: Remote destination in <user>@<host>:/<path>/ form. Defaults to $QPDA_DEPLOY_TARGET.
        root: Repository root: ``--root`` or the nearest checkout.
    """
    for command in deploy(root, target):
        print(shlex.join(command))
    return 0


@app.command(name="sync")
def _sync(*, check: bool = False, root: RepositoryRoot) -> int:
    """Render docs/ and the skill references.

    Args:
        check: Report drift without writing files.
        root: Repository root: ``--root`` or the nearest checkout.
    """
    differing = sync(root, check=check)
    verb = "differs" if check else "updated"
    for path in differing:
        print(f"{verb}: {path.relative_to(root)}")
    return 1 if check and differing else 0


@app.meta.default
def _launch(
    *tokens: Annotated[str, Parameter(show=False, allow_leading_hyphen=True)],
    root: Annotated[
        Path | None, Parameter(help="Repository root. Defaults to the nearest checkout.")
    ] = None,
) -> object:
    if not tokens:
        logger.error("a command is required")
        return 2
    command, bound, ignored = app.parse_args(tokens)
    repository = root.resolve() if root is not None else find_root(Path.cwd())
    if "root" in ignored:
        bound.arguments["root"] = repository
    return command(*bound.args, **bound.kwargs)


def _log_format(record: Record) -> str:
    """Loguru format for the CLI's stderr: ``qpdac: <level>: <message>``."""
    return f"qpdac: {record['level'].name.lower()}: {{message}}\n{{exception}}"


def main(argv: Sequence[str] | None = None) -> int:
    """Run the command-line interface and return its exit code."""
    logger.remove()
    sink = logger.add(sys.stderr, level="INFO", format=_log_format)
    try:
        return app.meta(argv, result_action="return_int_as_exit_code_else_zero")
    except QpdaError as error:
        logger.error("{}", error)
        return 2
    finally:
        logger.remove(sink)
