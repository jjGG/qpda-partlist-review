"""Measured tool profiles: citations from OpenAlex and repository history from git.

``profile_tool`` writes ``tools/<tool>.profile.json``; the network and git are reached only
through the injectable ``fetch`` and ``git`` functions.
"""

from __future__ import annotations

import datetime as dt
import json
import math
import os
import re
import shutil
import subprocess
import tempfile
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from collections.abc import Callable
from dataclasses import asdict, dataclass
from pathlib import Path

from qpda_partlist_review.errors import QpdaError
from qpda_partlist_review.fields import flag, integer, mapping, mappings, optional_text, text, texts
from qpda_partlist_review.tools import TOOLS_DIR, load_tool

OPENALEX_WORKS = "https://api.openalex.org/works/doi:"
"""OpenAlex works endpoint, followed by a DOI."""

USER_AGENT = "qpda-partlist-review"
"""User agent sent with HTTP requests."""

MAX_PERCENT = 100
"""The largest coverage percentage a report or log can state."""

ATTRIBUTION_TRAILERS = (
    "%(trailers:key=Assisted-by,key=AI-assisted-by,key=Generated-by,key=Co-authored-by)"
)
AI_ATTRIBUTION = re.compile(
    r"^AI-assisted-by:|\b(?:AI (?:coding agent|assistant)|Codex|ChatGPT|OpenAI|Claude Code|"
    r"Claude (?:Opus|Sonnet|Haiku)|"
    r"Anthropic|Copilot|Gemini|Cursor Bot)\b|cursoragent@|cursor\.com|@anthropic\.com",
    re.IGNORECASE | re.MULTILINE,
)
SOURCE_SUFFIXES = frozenset(
    [
        ".r",
        ".py",
        ".c",
        ".h",
        ".cc",
        ".cpp",
        ".hpp",
        ".js",
        ".jsx",
        ".ts",
        ".tsx",
        ".sh",
        ".rs",
        ".java",
    ]
)
EXCLUDED_DIRS = frozenset(
    [
        "benchmarks",
        "build",
        "data",
        "dist",
        "docs",
        "examples",
        "fixtures",
        "node_modules",
        "test",
        "tests",
        "vendor",
        "vendored",
        "vignettes",
    ]
)
COVERAGE_COMMAND = re.compile(
    rb"codecov|coveralls|covr\b|pytest[^\n]*--cov|coverage\s+(?:run|report|xml)|lcov",
    re.IGNORECASE,
)
LOG_COVERAGE = re.compile(
    r"(?:\bCoverage:\s*|\bTOTAL\s+[^\r\n%]*?\s)(\d+(?:\.\d+)?)%\s*$",
    re.MULTILINE,
)


@dataclass(frozen=True)
class RepositoryStats:
    """Evidence measured from the pinned revision and its reachable history."""

    revision: str
    first_revision: str
    last_revision: str
    first_ai_date: str | None
    first_ai_revision: str | None
    ai_commits: int
    source_lines: int
    ci_paths: tuple[str, ...]
    coverage_configured: bool
    coverage_percent: float | None = None
    coverage_source: str | None = None


@dataclass(frozen=True)
class GitHistory:
    """History of a repository up to a pinned version.

    Attributes:
        first_commit: Author date (YYYY-MM-DD) of the oldest commit.
        last_commit: Author date (YYYY-MM-DD) of the newest commit.
        commits: Number of commits reachable from the version.
        contributors: Number of distinct author e-mail addresses among those commits.
        tags: Number of tags reachable from the version.
        stats: Additional evidence, absent in profiles generated before it was collected.
    """

    first_commit: str
    last_commit: str
    commits: int
    contributors: int
    tags: int
    stats: RepositoryStats | None = None


@dataclass(frozen=True)
class ComponentProfile:
    """Measured history of one component."""

    name: str
    repository: str
    version: str
    history: GitHistory
    source: str


@dataclass(frozen=True)
class PaperProfile:
    """Measured citations of one paper."""

    doi: str
    cited_by_count: int
    source: str


@dataclass(frozen=True)
class ToolProfile:
    """The content of ``tools/<tool>.profile.json``."""

    tool: str
    measured_on: str
    components: tuple[ComponentProfile, ...]
    papers: tuple[PaperProfile, ...]


type FetchJson = Callable[[str], object]
"""Function returning the parsed JSON body of a URL."""

type GitHistoryFunction = Callable[[str, str], GitHistory]
"""Function returning the history of a repository URL up to a version."""


def openalex_url(doi: str) -> str:
    """Return the OpenAlex works URL for a DOI."""
    return OPENALEX_WORKS + urllib.parse.quote(doi, safe="/")


def fetch_json(url: str) -> object:
    """Return the parsed JSON body of an HTTP(S) or file URL.

    Raises:
        QpdaError: If the URL cannot be read or the body is not JSON.
    """
    # File URLs are allowed on purpose: tests and offline profiles read saved responses.
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})  # noqa: S310
    try:
        with urllib.request.urlopen(request, timeout=30) as response:  # noqa: S310
            body: bytes = response.read()
        return json.loads(body)
    except (OSError, ValueError) as error:
        msg = f"{url}: {error}"
        raise QpdaError(msg) from error


def git_history(repository: str, version: str) -> GitHistory:
    """Measure a repository's history up to ``version`` from a blobless clone.

    Args:
        repository: Clone URL or local path.
        version: Tag, branch or commit SHA.

    Returns:
        The measured history.

    Raises:
        QpdaError: If cloning or a git command fails.
    """
    with tempfile.TemporaryDirectory(prefix="qpda-profile-") as tmp:
        return _measure_repository(repository, version, Path(tmp) / "repo")


def _measure_repository(repository: str, version: str, clone: Path) -> GitHistory:
    target = str(clone)
    _git("clone", "--quiet", "--filter=blob:none", "--no-checkout", "--", repository, target)
    log = _git(
        "-C",
        target,
        "log",
        "-z",
        f"--format=%H%x00%as%x00%aE%x00{ATTRIBUTION_TRAILERS}",
        "--end-of-options",
        version,
    )
    fields = log.split("\0")[:-1]
    commits = list(zip(fields[::4], fields[1::4], fields[2::4], fields[3::4], strict=True))
    if not commits:
        msg = f"{repository} at {version}: no commits"
        raise QpdaError(msg)
    first = min(commits, key=lambda commit: commit[1])
    last = max(commits, key=lambda commit: commit[1])
    attributed = [commit for commit in commits if AI_ATTRIBUTION.search(commit[3])]
    first_ai = min(attributed, key=lambda commit: commit[1], default=None)
    revision = _git(
        "-C", target, "rev-parse", "--verify", "--end-of-options", f"{version}^{{commit}}"
    ).strip()
    tags = _git("-C", target, "tag", f"--merged={revision}")
    _git(
        "-C",
        target,
        "-c",
        "core.hooksPath=" + os.devnull,
        "checkout",
        "--quiet",
        "--detach",
        revision,
    )
    files = tuple(Path(path) for path in _git("-C", target, "ls-files", "-z").split("\0") if path)
    ci_paths = tuple(path for path in files if _is_ci_file(path))
    coverage_configs = tuple(
        path.as_posix()
        for path in ci_paths
        if _regular(clone / path) and COVERAGE_COMMAND.search((clone / path).read_bytes())
    )
    coverage, source = _coverage(clone, files, repository, revision, coverage_configs)
    return GitHistory(
        first_commit=first[1],
        last_commit=last[1],
        commits=len(commits),
        contributors=len({commit[2].lower() for commit in commits}),
        tags=len(tags.splitlines()),
        stats=RepositoryStats(
            revision=revision,
            first_revision=first[0],
            last_revision=last[0],
            first_ai_date=first_ai[1] if first_ai else None,
            first_ai_revision=first_ai[0] if first_ai else None,
            ai_commits=len(attributed),
            source_lines=sum(
                _source_lines(clone / path) for path in files if _is_source_file(path)
            ),
            ci_paths=tuple(path.as_posix() for path in ci_paths),
            coverage_configured=bool(coverage_configs),
            coverage_percent=coverage,
            coverage_source=source,
        ),
    )


def _is_ci_file(path: Path) -> bool:
    return (
        path.parent.as_posix() in (".github/workflows", ".buildkite", ".gitlab/ci")
        and path.suffix in (".yml", ".yaml")
    ) or path.as_posix() in {
        ".gitlab-ci.yml",
        ".travis.yml",
        ".circleci/config.yml",
        "appveyor.yml",
        ".appveyor.yml",
        "azure-pipelines.yml",
        "bitbucket-pipelines.yml",
        "Jenkinsfile",
    }


def _is_source_file(path: Path) -> bool:
    return (
        path.suffix.lower() in SOURCE_SUFFIXES
        and EXCLUDED_DIRS.isdisjoint(part.lower() for part in path.parts[:-1])
        and all(not part.startswith(".") for part in path.parts)
        and not path.stem.lower().startswith(("test_", "test-"))
        and not path.stem.lower().endswith(("_test", ".test", ".spec", ".min"))
    )


def _regular(path: Path) -> bool:
    return not path.is_symlink() and path.is_file()


def _source_lines(path: Path) -> int:
    if not _regular(path):
        return 0
    comment = b"#" if path.suffix.lower() in (".r", ".py", ".sh") else b"//"
    with path.open("rb") as source:
        return sum(bool(line.strip()) and not line.lstrip().startswith(comment) for line in source)


def _coverage(
    clone: Path,
    files: tuple[Path, ...],
    repository: str,
    revision: str,
    configs: tuple[str, ...],
) -> tuple[float | None, str | None]:
    for path in files:
        if path.as_posix() not in ("coverage.xml", "cobertura.xml", "coverage/coverage.xml"):
            continue
        if not _regular(clone / path):
            continue
        try:
            # A checked-out tool's own coverage report; defusedxml would add a dependency.
            report = ET.parse(clone / path).getroot()  # noqa: S314
            percent = _percentage(float(report.attrib["line-rate"]) * 100)
        except (ET.ParseError, KeyError, ValueError):
            continue
        if report.tag == "coverage" and percent is not None:
            return percent, path.as_posix()
    url = urllib.parse.urlsplit(repository)
    if url.hostname == "github.com" and configs:
        slug = url.path.strip("/").removesuffix(".git")
        source = f"https://api.codecov.io/api/v2/github/{slug}/totals/?sha={revision}"
        try:
            result = mapping(fetch_json(source), source)
            totals = mapping(result.get("totals"), source)
            percent = _percentage(totals.get("coverage"))
            if percent is not None:
                return percent, f"https://app.codecov.io/gh/{slug}/commit/{revision}"
        except QpdaError:
            pass
        workflow_paths = tuple(
            config for config in configs if config.startswith(".github/workflows/")
        )
        return _workflow_coverage(slug, revision, workflow_paths)
    return None, None


def _workflow_coverage(
    slug: str, revision: str, workflow_paths: tuple[str, ...]
) -> tuple[float | None, str | None]:
    gh = shutil.which("gh")
    if gh is None or not workflow_paths:
        return None, None
    api = f"repos/{slug}/actions"
    try:
        runs_endpoint = f"{api}/runs?head_sha={revision}&status=success&per_page=30"
        runs = mappings(mapping(json.loads(_gh(gh, runs_endpoint)), api), "workflow_runs", api)
        for run, where in runs:
            if run.get("head_sha") != revision or run.get("path") not in workflow_paths:
                continue
            run_id = integer(run, "id", where)
            jobs_endpoint = f"{api}/runs/{run_id}/jobs?per_page=50"
            jobs = mappings(mapping(json.loads(_gh(gh, jobs_endpoint)), api), "jobs", api)
            for job, job_where in jobs:
                if job.get("conclusion") != "success":
                    continue
                steps = mappings(job, "steps", job_where, optional=True)
                if not any(
                    "coverage" in text(step, "name", label).lower()
                    and step.get("conclusion") == "success"
                    for step, label in steps
                ):
                    continue
                job_id = integer(job, "id", job_where)
                log = _gh(gh, f"{api}/jobs/{job_id}/logs")
                match = LOG_COVERAGE.search(log)
                if match and (percent := _percentage(match[1])) is not None:
                    return percent, f"https://github.com/{slug}/actions/runs/{run_id}/job/{job_id}"
    except (OSError, subprocess.SubprocessError, QpdaError, ValueError):
        pass
    return None, None


def _gh(executable: str, endpoint: str) -> str:
    return subprocess.check_output(  # noqa: S603 (argument list, no shell)
        [executable, "api", endpoint],
        text=True,
        errors="replace",
        stderr=subprocess.DEVNULL,
        timeout=15,
    )


def _percentage(value: object) -> float | None:
    if isinstance(value, (int, float, str)) and not isinstance(value, bool):
        try:
            number = float(value)
        except (ValueError, OverflowError):
            return None
        if math.isfinite(number) and 0 <= number <= MAX_PERCENT:
            return number
    return None


def profile_path(root: Path, tool_id: str) -> Path:
    """Return the path of a tool's profile."""
    return root / TOOLS_DIR / f"{tool_id}.profile.json"


def profile_tool(
    root: Path,
    tool_id: str,
    fetch: FetchJson = fetch_json,
    git: GitHistoryFunction = git_history,
) -> Path:
    """Measure a tool and write ``tools/<tool>.profile.json``.

    Each component's history and repository statistics are measured at its pinned version.
    Paper citation counts come from OpenAlex. The profile records sources and the date.

    Args:
        root: Repository root.
        tool_id: Tool id.
        fetch: Returns the parsed JSON of a URL.
        git: Returns the history of a repository up to a version.

    Returns:
        Path of the written profile.

    Raises:
        QpdaError: If the tool entry is invalid or a measurement fails.
    """
    entry = load_tool(root, tool_id)
    components = [
        ComponentProfile(
            name=component.name,
            repository=component.repository,
            version=component.version,
            history=git(component.repository, component.version),
            source=(
                f"git clone --filter=blob:none {component.repository}; "
                f"git log {component.version}; git tag --merged {component.version}; "
                "inspect the tracked files at the pinned revision"
            ),
        )
        for component in entry.components
    ]
    papers = [_paper(doi, fetch) for doi in entry.papers]
    profile = ToolProfile(
        tool=tool_id,
        measured_on=dt.date.today().isoformat(),
        components=tuple(components),
        papers=tuple(papers),
    )
    path = profile_path(root, tool_id)
    path.write_text(
        json.dumps(_profile_json(profile), indent=2, ensure_ascii=False) + "\n", "utf-8"
    )
    return path


def load_profile(root: Path, tool_id: str) -> ToolProfile | None:
    """Read a tool's profile, or return None if the tool has not been profiled.

    Raises:
        QpdaError: If the profile exists but is invalid.
    """
    path = profile_path(root, tool_id)
    if not path.is_file():
        return None
    where = f"{TOOLS_DIR}/{path.name}"
    try:
        data = mapping(json.loads(path.read_text(encoding="utf-8")), where)
    except json.JSONDecodeError as error:
        msg = f"{where}: invalid JSON: {error}"
        raise QpdaError(msg) from error
    return ToolProfile(
        tool=text(data, "tool", where),
        measured_on=text(data, "measured_on", where),
        components=tuple(
            ComponentProfile(
                name=text(item, "name", label),
                repository=text(item, "repository", label),
                version=text(item, "version", label),
                history=GitHistory(
                    first_commit=text(item, "first_commit", label),
                    last_commit=text(item, "last_commit", label),
                    commits=integer(item, "commits", label),
                    contributors=integer(item, "contributors", label),
                    tags=integer(item, "tags", label),
                    stats=_read_stats(item.get("stats"), f"{label}.stats"),
                ),
                source=text(item, "source", label),
            )
            for item, label in mappings(data, "components", where)
        ),
        papers=tuple(
            PaperProfile(
                doi=text(item, "doi", label),
                cited_by_count=integer(item, "cited_by_count", label),
                source=text(item, "source", label),
            )
            for item, label in mappings(data, "papers", where)
        ),
    )


def _read_stats(value: object, where: str) -> RepositoryStats | None:
    if value is None:
        return None
    data = mapping(value, where)
    return RepositoryStats(
        revision=text(data, "revision", where),
        first_revision=text(data, "first_revision", where),
        last_revision=text(data, "last_revision", where),
        first_ai_date=optional_text(data, "first_ai_date", where),
        first_ai_revision=optional_text(data, "first_ai_revision", where),
        ai_commits=integer(data, "ai_commits", where),
        source_lines=integer(data, "source_lines", where),
        ci_paths=texts(data, "ci_paths", where),
        coverage_configured=flag(data, "coverage_configured", where),
        coverage_percent=_percentage(data.get("coverage_percent")),
        coverage_source=optional_text(data, "coverage_source", where),
    )


def _paper(doi: str, fetch: FetchJson) -> PaperProfile:
    url = openalex_url(doi)
    work = mapping(fetch(url), url)
    return PaperProfile(doi=doi, cited_by_count=integer(work, "cited_by_count", url), source=url)


def _profile_json(profile: ToolProfile) -> dict[str, object]:
    return {
        "schema": 1,
        "tool": profile.tool,
        "measured_on": profile.measured_on,
        "components": [
            {
                "name": component.name,
                "repository": component.repository,
                "version": component.version,
                "first_commit": component.history.first_commit,
                "last_commit": component.history.last_commit,
                "commits": component.history.commits,
                "contributors": component.history.contributors,
                "tags": component.history.tags,
                "stats": asdict(component.history.stats) if component.history.stats else None,
                "source": component.source,
            }
            for component in profile.components
        ],
        "papers": [
            {"doi": paper.doi, "cited_by_count": paper.cited_by_count, "source": paper.source}
            for paper in profile.papers
        ],
    }


def _git(*arguments: str) -> str:
    command = ["git", *arguments]
    completed = subprocess.run(  # noqa: S603 (argument list, no shell)
        command,
        capture_output=True,
        text=True,
        errors="replace",
        env={**os.environ, "GIT_TERMINAL_PROMPT": "0", "GIT_LFS_SKIP_SMUDGE": "1"},
        check=False,
    )
    if completed.returncode != 0:
        msg = f"{' '.join(command)} failed: {completed.stderr.strip()}"
        raise QpdaError(msg)
    return completed.stdout
