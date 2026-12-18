"""The ``qpdac`` command line."""

from __future__ import annotations

import json
import os
import re
import shlex
import shutil
import sys
from contextlib import contextmanager
from pathlib import Path
from subprocess import CalledProcessError
from subprocess import run as run_process
from tempfile import TemporaryDirectory
from typing import TYPE_CHECKING, Annotated, Literal
from zipfile import BadZipFile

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
    build_viewer,
    check_draft,
    check_prompt,
    checksums,
    clone_tool,
    default_replacements,
    find_root,
    import_history,
    install_viewer,
    load_registry,
    load_round,
    load_tool,
    prepare_round,
    primary_config,
    primary_workspace,
    profile_tool,
    publish_result,
    publish_sets,
    publish_site,
    redact_file,
    render_prompt,
    run,
    scan_task,
    seed_results,
    selected_sets,
    serve,
    serve_archives,
    set_workspace,
    stage_site,
    sync,
    sync_round,
    write_export,
    write_prompts,
    write_results,
    write_review_zip,
    write_snapshot,
)
from qpda_partlist_review.feature_checks import configured_checker, resolve_check

if TYPE_CHECKING:
    from collections.abc import Generator, Sequence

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


@contextmanager
def _workspace(root: Path, set_id: str | None) -> Generator[Path]:
    """Select one independent round, or the working directory of a legacy checkout."""
    if not (root / "output").is_dir():
        yield root
        return
    if set_id == "all":
        msg = "Choose one comparison set for this command"
        raise QpdaError(msg)
    with set_workspace(root, selected_sets(root, set_id)[0]) as work:
        yield work


@app.command(name="check-draft")
def _check_draft() -> int:
    """Validate the draft in the current scan or review directory without submitting it."""
    report = check_draft(Path.cwd())
    print(f"{report.name} passed validation.")
    return 0


@app.command(name="render-prompt")
def _render_prompt(
    tool: str,
    run_id: str,
    /,
    *,
    kind: PromptKind = "review",
    report: Path | None = None,
    set_id: SetOption = None,
    root: RepositoryRoot,
) -> int:
    """Print the prompt of one run.

    Args:
        tool: Tool id.
        run_id: Run id from config/runs.tsv or features for an independent scan.
        kind: Prompt to render.
        report: The primary report.md or features.md for an adversary prompt.
        set_id: Comparison id.
        root: Repository root: ``--root`` or the nearest checkout.
    """
    reviewed = None if report is None else report.resolve().parent
    with _workspace(root, set_id) as work:
        if run_id == "features":
            task = scan_task(work, selected_sets(work, set_id)[0], tool)
            if kind == "adversary":
                if not report:
                    msg = "Supply the feature scan with --report"
                    raise QpdaError(msg)
                check = resolve_check(work, task, report, configured_checker(work))
                sys.stdout.write(check.prompt(check.structure(work, work / "clones" / tool)))
            else:
                sys.stdout.write(task.prompt)
        else:
            sys.stdout.write(render_prompt(work, kind, tool, run_id, reviewed))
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
        print(path.resolve() if (root / "build").is_symlink() else path.relative_to(root))
    return 0


@app.command(name="prepare-round")
def _prepare_round(*labels: str, root: RepositoryRoot, set_id: SetOption = None) -> int:
    """Record pins and intended primary labels, defaulting to all configured reviewers."""
    with _workspace(root, set_id) as work:
        prepare_round(
            work, labels, set_id=set_id or (selected_sets(root, None)[0] if work != root else None)
        )
    return 0


@app.command(name="sync-round")
def _sync_round(target: str, /, *, root: RepositoryRoot, set_id: SetOption = None) -> int:
    """Merge compatible manifests and sync new review files both ways with a round folder."""
    with _workspace(root, set_id) as work:
        sync_round(
            work,
            target if work == root else f"{target.rstrip('/')}/{selected_sets(root, set_id)[0]}",
        )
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
    set_id: Annotated[str, Parameter(name="--set")] = "qpda",
    model: str | None = None,
    out: Path | None = None,
    dry_run: bool = False,
    root: RepositoryRoot,
) -> int:
    """Run a complete primary review round with Google Antigravity CLI (agy).

    Args:
        set_id: One comparison ID from config/sets.tsv.
        model: Override the new round model in config/gemini.yaml.
        out: Round folder. Defaults to gemini-<set> beside the checkout.
        dry_run: Show the full scope without cloning tools or calling Gemini.
        root: Repository root: ``--root`` or the nearest checkout.
    """
    if set_id == "all":
        msg = "Choose one comparison set for this command"
        raise QpdaError(msg)
    jobs = load_registry(root).select(set_id)
    folder = root.parent / f"gemini-{set_id}" if out is None else out.resolve()
    settings = primary_config(root, folder, "gemini", model)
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
    stage: Literal["review", "adversary", "features", "feature-adversary", "profile", "all"],
    /,
    *,
    set_id: SetOption = None,
    dry_run: bool = False,
    tools: str | None = None,
    root: RepositoryRoot,
) -> int:
    """Run a stage of the full Snakemake review grid.

    Args:
        stage: Stage at which to stop, or all to build the full grid and site.
        set_id: Comparison id or all. The site always includes every set.
        dry_run: List jobs without running them.
        tools: Comma-separated tool IDs to select for a pilot.
        root: Repository root: ``--root`` or the nearest checkout.
    """
    if set_id:
        load_registry(root).select(set_id)
    return _run_grid(
        root,
        stage,
        set_id,
        dry_run=dry_run,
        jobs=6,
        harnesses=os.environ.get("HARNESSES"),
        tools=tools,
    )


def _run_grid(
    root: Path,
    stage: str,
    set_id: str | None,
    *,
    dry_run: bool,
    jobs: int,
    harnesses: str | None,
    tools: str | None = None,
) -> int:
    """Run the requested stage of the shared Snakemake workflow."""
    target = "all" if stage == "all" else f"selected_{stage.replace('-', '_')}"
    command = [sys.executable, "-m", "snakemake", "-s", "workflow.smk", target, "--keep-going"]
    if stage in {"features", "feature-adversary"}:
        command.append("--rerun-incomplete")
    if stage == "feature-adversary":
        # Only invalid or absent checks enter this stage. A corrupt run may
        # still have all five output paths, so file existence cannot decide reuse.
        command.append("--forceall")
    command.extend(["-j", "1" if dry_run or stage == "profile" else str(jobs)])
    if dry_run:
        command.append("--dry-run")
    command.extend(["--resources", "qwen=2", "deepseek=2", "codex=2"])
    settings: list[str] = []
    if tools:
        settings.append("tools=" + json.dumps([t.strip() for t in tools.split(",")]))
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
    set_id: SetOption = None,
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
        run_id: Run id from config/runs.tsv or features for an independent scan.
        harness: Review harness.
        model: Model id. For pi, use <provider>/<model id>.
        kind: Review to run.
        report: The primary report.md or features.md for an adversary run.
        set_id: Comparison id.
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
        scan_set=selected_sets(root, set_id)[0] if run_id == "features" else None,
    )
    with _workspace(root, set_id) as work:
        result = run(work, request)
        print(f"run directory: {result.run_dir}")
        print(f"command: {shlex.join(result.command)}")
        if result.destination is not None:
            print(f"copied to: {result.destination.resolve()}")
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
def _snapshot(*, out: Path = SNAPSHOT_DIR, root: RepositoryRoot, set_id: SetOption = None) -> int:
    """Write the review round, sessions and export included, as one zip.

    Args:
        out: Folder for the snapshot.
        set_id: Comparison id.
        root: Repository root: ``--root`` or the nearest checkout.
    """
    with _workspace(root, set_id) as work:
        folder = work / out
        if work != root and out == SNAPSHOT_DIR:
            folder = root / "output/versions" / selected_sets(root, set_id)[0]
        path = write_snapshot(work, folder)
        print(path.relative_to(root) if work == root else path.resolve())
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
def _export(
    *, out: Path = Path("build/data"), root: RepositoryRoot, set_id: SetOption = None
) -> int:
    """Write the comparison as data to qpdac.json.

    Args:
        out: Folder for qpdac.json.
        set_id: Comparison id.
        root: Repository root: ``--root`` or the nearest checkout.
    """
    with _workspace(root, set_id) as work:
        print(write_export(work, work / out).resolve())
    return 0


@app.command(name="site")
def _site(*, root: RepositoryRoot) -> int:
    """Stage the guides and report pages in docs/site-src/."""
    print(stage_site(root))
    return 0


@app.command(name="build-site")
def _build_site(
    *, root: RepositoryRoot, set_id: SetOption = None, viewer_only: bool = False
) -> int:
    """Build the shared site, optionally refreshing just one independent round.

    Args:
        root: Repository root.
        set_id: Comparison to rebuild.
        viewer_only: Reuse all published comparisons and guides with the packaged viewer.
    """
    if viewer_only:
        print(publish_sets(root))
        return 0
    if not (root / "output").is_dir():
        return _build_round(root)
    for name in selected_sets(root, set_id or "all"):
        if not (root / "output" / name / "reviews/round.json").is_file():
            msg = f"Missing round for {name}. Run qpdac prepare-round --set {name}."
            raise QpdaError(msg)
        with set_workspace(root, name) as work:
            shutil.copytree(
                root / "docs",
                work / "docs",
                ignore=shutil.ignore_patterns("site-src", "site", ".cache"),
            )
            if status := _build_round(work, history=root / "output/versions" / name):
                return status
    print(publish_sets(root))
    return 0


def _guides(root: Path) -> int:
    """Build the static guide and review pages."""
    print(stage_site(root))
    result = run_process(
        [sys.executable, "-m", "zensical", "build", "--clean"], cwd=root / "docs", check=False
    )
    return result.returncode


def _build_round(root: Path, *, history: Path | None = None) -> int:
    """Replace a local preview only after the full candidate has built."""
    if status := _guides(root):
        return status
    site = root / PUBLISHED_SITE
    site.parent.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=site.parent) as tmp:
        staged = Path(tmp) / "site"
        if history is None:
            publish_site(root, staged)
        else:
            write_results(root, staged, history)
        if site.exists():
            site.rename(Path(tmp) / "previous")
        staged.rename(site)
    print(site)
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
def _view(
    *archives: Path, site: Path = PUBLISHED_SITE, port: int = VIEW_PORT, root: RepositoryRoot
) -> int:
    """Open one or more release ZIPs, or serve the built site if none are given.

    Args:
        archives: Data ZIPs from Downloads, relative to the current directory.
        site: Folder of the built site.
        port: Local HTTP port.
        root: Repository root: ``--root`` or the nearest checkout.
    """
    if archives:
        serve_archives(archives, port=port)
    else:
        serve(root / site, port=port)
    return 0


@app.command(name="build-viewer")
def _build_viewer(artifact: Path, /, *, commit: str) -> int:
    """Package a standalone viewer artifact and print its SHA-256."""
    print(build_viewer(artifact, commit))
    return 0


@app.command(name="install-viewer")
def _install_viewer(site: Path, artifact: Path, /, *, commit: str, sha256: str, base: str) -> int:
    """Install a verified viewer. Base is the installed commit or none on first install."""
    install_viewer(site, artifact, commit, sha256, base)
    return 0


@app.command(name="seed-results")
def _seed_results(site: Path, legacy: Path, /) -> int:
    """Seed a new destination from an existing public site and print its generation."""
    print(seed_results(site, legacy))
    return 0


@app.command(name="import-history")
def _import_history(*, root: RepositoryRoot) -> int:
    """Index legacy local results once for preview."""
    import_history(root)
    return 0


def _build_result(root: Path, name: str, target: Path, history: Path) -> None:
    """Freeze saved evidence once for both the guides and export, away from live round files."""
    with set_workspace(root, name) as work:
        for name_in_checkout in ("config", "tools", "prompts"):
            link = work / name_in_checkout
            original = link.resolve()
            link.unlink()
            shutil.copytree(original, link)
        reviews = work / "reviews"
        source = reviews.resolve()
        before = checksums(source)
        reviews.unlink()
        shutil.copytree(source, reviews)
        if checksums(reviews) != before or checksums(source) != before:
            msg = "Review evidence changed during snapshot"
            raise QpdaError(msg)
        # Isolate this build from private snapshots and the local preview history.
        (work / "build").unlink()
        (work / "build").mkdir()
        shutil.copytree(
            root / "docs",
            work / "docs",
            ignore=shutil.ignore_patterns("site-src", "site", ".cache"),
        )
        if _guides(work):
            msg = "Could not build result guides"
            raise QpdaError(msg)
        write_results(work, target, history)


@app.command(name="publish-result")
def _publish_result(
    site: Path,
    /,
    *,
    name: Annotated[str, Parameter(name="--set")],
    base: str,
    restore: str | None = None,
    root: RepositoryRoot,
) -> int:
    """Publish one saved comparison or restore it from an earlier catalog generation."""

    def build(target: Path, history: Path) -> None:
        _build_result(root, name, target, history)

    print(publish_result(site, name, base, restore or build))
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
    if "root" not in ignored:
        return command(*bound.args, **bound.kwargs)
    repository = root.resolve() if root is not None else find_root(Path.cwd())
    # Expand "all" into isolated invocations, including a separate Snakemake state per set.
    if command in (_grid, _prompts, _clone) and (repository / "output").is_dir():
        for name in selected_sets(repository, bound.arguments.get("set_id")):
            with set_workspace(repository, name) as work:
                bound.arguments.update(root=work, set_id=name)
                if code := command(*bound.args, **bound.kwargs):
                    return code
        return 0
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
    except (QpdaError, OSError, ValueError, BadZipFile, KeyError) as error:
        logger.error("{}", error)
        return 2
    finally:
        logger.remove(sink)
