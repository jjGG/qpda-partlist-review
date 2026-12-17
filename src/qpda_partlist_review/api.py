"""Public interface of qpda_partlist_review; other code, the CLI included, imports from here."""

from __future__ import annotations

from qpda_partlist_review.bundle import build_viewer, checksums
from qpda_partlist_review.check import CheckResult, check_prompt
from qpda_partlist_review.clones import Clone, clone_tool
from qpda_partlist_review.deploy import install_viewer, publish_result, seed_results
from qpda_partlist_review.errors import QpdaError
from qpda_partlist_review.export import export_data, write_export
from qpda_partlist_review.features import scan_task
from qpda_partlist_review.partlist import (
    Chapter,
    Feature,
    Partlist,
    Run,
    Section,
    Standard,
    find_root,
    load_partlist,
)
from qpda_partlist_review.portable import serve_archives
from qpda_partlist_review.profile import GitHistory, fetch_json, git_history, profile_tool
from qpda_partlist_review.prompts import PromptKind, prompt_kind, render_prompt, write_prompts
from qpda_partlist_review.publish import (
    PUBLISHED_SITE,
    VIEW_PORT,
    import_history,
    publish_sets,
    publish_site,
    serve,
    write_results,
)
from qpda_partlist_review.redact import default_replacements, redact_file, redact_text
from qpda_partlist_review.reports import AdversaryReview, Review, load_adversary, load_review
from qpda_partlist_review.rounds import load_round, prepare_round, sync_round
from qpda_partlist_review.runinfo import model_slug
from qpda_partlist_review.runner import (
    HARNESSES,
    Harness,
    RunRequest,
    RunResult,
    check_draft,
    claude_command,
    gemini_command,
    parse_harness,
    pi_command,
    run,
)
from qpda_partlist_review.sessions import SessionFormat, first_user_message, session_format
from qpda_partlist_review.sets import load_registry
from qpda_partlist_review.site import stage_site
from qpda_partlist_review.snapshot import SNAPSHOT_DIR, write_review_zip, write_snapshot
from qpda_partlist_review.sync import sync
from qpda_partlist_review.tools import Component, ToolEntry, load_tool, tool_ids
from qpda_partlist_review.workflow import (
    Reviewer,
    primary_config,
    primary_workspace,
    selected_sets,
    set_workspace,
)

__all__ = [
    "HARNESSES",
    "PUBLISHED_SITE",
    "SNAPSHOT_DIR",
    "VIEW_PORT",
    "AdversaryReview",
    "Chapter",
    "CheckResult",
    "Clone",
    "Component",
    "Feature",
    "GitHistory",
    "Harness",
    "Partlist",
    "PromptKind",
    "QpdaError",
    "Review",
    "Reviewer",
    "Run",
    "RunRequest",
    "RunResult",
    "Section",
    "SessionFormat",
    "Standard",
    "ToolEntry",
    "build_viewer",
    "check_draft",
    "check_prompt",
    "checksums",
    "claude_command",
    "clone_tool",
    "default_replacements",
    "export_data",
    "fetch_json",
    "find_root",
    "first_user_message",
    "gemini_command",
    "git_history",
    "import_history",
    "install_viewer",
    "load_adversary",
    "load_partlist",
    "load_registry",
    "load_review",
    "load_round",
    "load_tool",
    "model_slug",
    "parse_harness",
    "pi_command",
    "prepare_round",
    "primary_config",
    "primary_workspace",
    "profile_tool",
    "prompt_kind",
    "publish_result",
    "publish_sets",
    "publish_site",
    "redact_file",
    "redact_text",
    "render_prompt",
    "run",
    "scan_task",
    "seed_results",
    "selected_sets",
    "serve",
    "serve_archives",
    "session_format",
    "set_workspace",
    "stage_site",
    "sync",
    "sync_round",
    "tool_ids",
    "write_export",
    "write_prompts",
    "write_results",
    "write_review_zip",
    "write_snapshot",
]
