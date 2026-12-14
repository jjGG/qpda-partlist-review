"""The ``qpda`` command line."""

from __future__ import annotations

import argparse
import os
import shlex
import sys
from collections.abc import Callable
from pathlib import Path
from subprocess import run as run_process

from qpda_partlist_review.api import (
    HARNESSES,
    PUBLISHED_SITE,
    SNAPSHOT_DIR,
    VIEW_PORT,
    QpdaError,
    check_prompt,
    clone_tool,
    default_replacements,
    deploy,
    find_root,
    load_tool,
    parse_harness,
    profile_tool,
    prompt_kind,
    publish_site,
    redact_file,
    render_prompt,
    run,
    serve,
    stage_site,
    sync,
    tool_ids,
    write_export,
    write_prompts,
    write_snapshot,
)

type Handler = Callable[[argparse.Namespace, Path], int]


def _render_prompt(args: argparse.Namespace, root: Path) -> int:
    reviewed = None if args.report is None else args.report.resolve().parent
    sys.stdout.write(render_prompt(root, prompt_kind(args.kind), args.tool, args.run, reviewed))
    return 0


def _clone(args: argparse.Namespace, root: Path) -> int:
    for tool in args.tools or tool_ids(root):
        for clone in clone_tool(root, tool, load_tool(root, tool).components):
            print(f"{tool}/{clone.name}: {clone.repository} at {clone.version}, {clone.commit}")
    return 0


def _prompts(args: argparse.Namespace, root: Path) -> int:
    for path in write_prompts(root, root / args.out):
        print(path.relative_to(root))
    return 0


def _grid(args: argparse.Namespace, root: Path) -> int:
    stage, dry_run = args.stage, args.dry_run
    command = [sys.executable, "-m", "snakemake", "-s", "workflow.smk", "all", "--keep-going"]
    if stage != "all":
        command.extend(["--until", stage])
    command.extend(["-j", "1" if dry_run or stage == "profile" else "6"])
    if dry_run:
        command.append("--dry-run")
    command.extend(["--resources", "qwen=2", "deepseek=2", "codex=2"])
    if harnesses := os.environ.get("HARNESSES"):
        command.extend(["--config", f"harnesses={harnesses}"])
    return run_process(command, cwd=root, check=False).returncode


def _run(args: argparse.Namespace, root: Path) -> int:
    result = run(
        root,
        args.tool,
        args.run,
        parse_harness(args.harness),
        args.model,
        kind=prompt_kind(args.kind),
        report=args.report,
        workdir_base=args.workdir_base,
        pi_agent_dir=args.pi_agent_dir,
        codex_home=args.codex_home,
        execute=not args.dry_run,
        timeout_s=None if args.timeout_min is None else args.timeout_min * 60,
        effort=args.effort,
        force=args.force,
    )
    print(f"run directory: {result.run_dir}")
    print(f"command: {shlex.join(result.command)}")
    if result.destination is not None:
        print(f"copied to: {result.destination}")
    return 0


def _check_prompt(args: argparse.Namespace, root: Path) -> int:
    result = check_prompt(args.run_dir)
    sys.stdout.write(result.summary())
    return 0 if result.passed else 1


def _snapshot(args: argparse.Namespace, root: Path) -> int:
    print(write_snapshot(root, root / args.out).relative_to(root))
    return 0


def _redact(args: argparse.Namespace, root: Path) -> int:
    replacements = default_replacements(args.run_dir)
    for path in args.paths:
        applied = redact_file(path, replacements)
        print(f"{path}: {len(applied)} replacements")
        for entry in applied:
            print(f"  {entry}")
    return 0


def _profile(args: argparse.Namespace, root: Path) -> int:
    print(profile_tool(root, args.tool))
    return 0


def _export(args: argparse.Namespace, root: Path) -> int:
    print(write_export(root, root / args.out))
    return 0


def _site(args: argparse.Namespace, root: Path) -> int:
    print(stage_site(root))
    return 0


def _publish(args: argparse.Namespace, root: Path) -> int:
    print(publish_site(root, root / args.site))
    return 0


def _view(args: argparse.Namespace, root: Path) -> int:
    serve(root / args.site, port=args.port)
    return 0


def _deploy(args: argparse.Namespace, root: Path) -> int:
    for command in deploy(root, args.target):
        print(shlex.join(command))
    return 0


def _sync(args: argparse.Namespace, root: Path) -> int:
    differing = sync(root, check=args.check)
    verb = "differs" if args.check else "updated"
    for path in differing:
        print(f"{verb}: {path.relative_to(root)}")
    return 1 if args.check and differing else 0


def build_parser() -> argparse.ArgumentParser:
    """Return the argument parser of ``qpda``."""
    parser = argparse.ArgumentParser(
        prog="qpdac",
        description="Run-by-run review of QPDA tools: prompts, runs, checks, comparison.",
    )
    parser.add_argument(
        "--root",
        type=Path,
        help="repository root (default: nearest folder with config/partlist.yaml)",
    )
    commands = parser.add_subparsers(dest="command", required=True, metavar="COMMAND")

    command = commands.add_parser("render-prompt", help="print the prompt of one run")
    _add_run_target(command)
    command.add_argument("--report", type=Path, help="adversary prompts: the checked report.md")
    command.set_defaults(handler=_render_prompt)

    command = commands.add_parser(
        "clone", help="check out each component of the tools at its pinned version, once"
    )
    command.add_argument("tools", nargs="*", help="tool ids (default: every tool)")
    command.set_defaults(handler=_clone)

    command = commands.add_parser(
        "prompts", help="write the review prompt of every tool and run in the comparison"
    )
    command.add_argument(
        "--out", type=Path, default=Path("build/prompts"), help="folder (default: build/prompts)"
    )
    command.set_defaults(handler=_prompts)

    command = commands.add_parser("grid", help="run or preview the Snakemake review grid")
    command.add_argument("stage", choices=("review", "adversary", "profile", "all"))
    command.add_argument("--dry-run", action="store_true", help="list jobs without running them")
    command.set_defaults(handler=_grid)

    command = commands.add_parser("run", help="run a review or adversary review in a fresh folder")
    _add_run_target(command)
    command.add_argument("--harness", required=True, choices=HARNESSES)
    command.add_argument("--model", required=True, help="model id; for pi <provider>/<model id>")
    command.add_argument("--report", type=Path, help="adversary runs: the checked report.md")
    command.add_argument("--workdir-base", type=Path, help="folder for the run directory")
    command.add_argument("--pi-agent-dir", type=Path, help="pi agent folder (default ~/.pi/agent)")
    command.add_argument(
        "--codex-home",
        type=Path,
        metavar="DIR",
        help="home folder for codex runs (default $QPDA_CODEX_HOME or ~/.config/qpda/codex-home)",
    )
    command.add_argument("--effort", help="claude-code only: low, medium, high, xhigh or max")
    command.add_argument(
        "--timeout-min", type=float, metavar="MIN", help="stop the harness after MIN minutes"
    )
    command.add_argument(
        "--dry-run", action="store_true", help="prepare the run directory, do not execute"
    )
    command.add_argument(
        "--force", action="store_true", help="replace a saved run, session included"
    )
    command.set_defaults(handler=_run)

    command = commands.add_parser("check-prompt", help="check a run's first message vs prompt.md")
    command.add_argument("run_dir", type=Path, help="folder with report.md or adversary.md")
    command.set_defaults(handler=_check_prompt)

    command = commands.add_parser(
        "snapshot", help="write the review round, sessions and export included, as one zip"
    )
    command.add_argument(
        "--out", type=Path, default=SNAPSHOT_DIR, help=f"folder (default: {SNAPSHOT_DIR})"
    )
    command.set_defaults(handler=_snapshot)

    command = commands.add_parser("redact", help="replace run and home paths in files, in place")
    command.add_argument("paths", type=Path, nargs="+", help="files to redact")
    command.add_argument("--run-dir", type=Path, required=True, help="run directory to replace")
    command.set_defaults(handler=_redact)

    command = commands.add_parser(
        "profile", help="measure a tool's repository statistics and citations"
    )
    command.add_argument("tool", help="tool id")
    command.set_defaults(handler=_profile)

    command = commands.add_parser("export", help="write the comparison as data to qpdac.json")
    command.add_argument(
        "--out", type=Path, default=Path("build/data"), help="folder (default: build/data)"
    )
    command.set_defaults(handler=_export)

    command = commands.add_parser(
        "site", help="stage the guides and report pages in docs/site-src/"
    )
    command.set_defaults(handler=_site)

    command = commands.add_parser(
        "publish",
        help="write the viewer, the export, the built guides and the round zips into a folder",
    )
    command.add_argument(
        "site",
        nargs="?",
        type=Path,
        default=PUBLISHED_SITE,
        help=f"empty folder (default: {PUBLISHED_SITE})",
    )
    command.set_defaults(handler=_publish)

    command = commands.add_parser("view", help="serve the published site until interrupted")
    command.add_argument(
        "--site", type=Path, default=PUBLISHED_SITE, help=f"folder (default: {PUBLISHED_SITE})"
    )
    command.add_argument("--port", type=int, default=VIEW_PORT, help=f"port (default: {VIEW_PORT})")
    command.set_defaults(handler=_view)

    command = commands.add_parser(
        "deploy", help=f"copy the published site in {PUBLISHED_SITE}/ to a web folder"
    )
    command.add_argument("--target", help="<user>@<host>:/<path>/ (default: $QPDA_DEPLOY_TARGET)")
    command.set_defaults(handler=_deploy)

    command = commands.add_parser("sync", help="render docs/ and the skill references")
    command.add_argument("--check", action="store_true", help="report drift, change nothing")
    command.set_defaults(handler=_sync)
    return parser


def _add_run_target(command: argparse.ArgumentParser) -> None:
    command.add_argument("tool", help="tool id")
    command.add_argument("run", help="run id, from config/runs.tsv")
    command.add_argument("--kind", choices=("review", "adversary"), default="review")


def main(argv: list[str] | None = None) -> int:
    """Run ``qpda``.

    Args:
        argv: Arguments without the program name; defaults to ``sys.argv[1:]``.

    Returns:
        Exit status: 0 on success, 1 for a failed check or drift, 2 for an error.
    """
    args = build_parser().parse_args(argv)
    handler: Handler = args.handler
    try:
        root = args.root.resolve() if args.root else find_root(Path.cwd())
        return handler(args, root)
    except QpdaError as error:
        print(f"qpda: error: {error}", file=sys.stderr)
        return 2
