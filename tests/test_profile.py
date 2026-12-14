"""Tests for tool profiles, with recorded OpenAlex responses and local git repositories."""

from __future__ import annotations

import datetime as dt
import json
import os
import shlex
import subprocess
import sys
from dataclasses import replace
from typing import TYPE_CHECKING

import pytest

from qpda_partlist_review.errors import QpdaError
from qpda_partlist_review.profile import (
    GitHistory,
    RepositoryStats,
    fetch_json,
    git_history,
    load_profile,
    openalex_url,
    profile_tool,
)
from support import DATA, make_executable, replace_in

if TYPE_CHECKING:
    from pathlib import Path

WORK = DATA / "openalex" / "work.json"
"""Recorded OpenAlex works response."""

HISTORY = GitHistory(
    first_commit="2019-03-01", last_commit="2026-11-30", commits=812, contributors=9, tags=41
)

STATS = RepositoryStats(
    revision="a" * 40,
    first_revision="b" * 40,
    last_revision="a" * 40,
    first_ai_date="2025-02-03",
    first_ai_revision="c" * 40,
    ai_commits=3,
    source_lines=1200,
    ci_paths=(".github/workflows/check.yml",),
    coverage_configured=True,
    coverage_percent=81.5,
    coverage_source="coverage.xml",
)


def _recorded_openalex(url: str) -> object:
    assert url == "https://api.openalex.org/works/doi:10.1234/alpha.2024.1"
    return json.loads(WORK.read_text(encoding="utf-8"))


def _fake_git(repository: str, version: str) -> GitHistory:
    assert repository.startswith("https://example.org/alpha/")
    assert version in ("v1.2.0", "0123456789abcdef0123456789abcdef01234567")
    return HISTORY


def test_profile_tool_writes_measurements_and_sources(repo: Path) -> None:
    path = profile_tool(repo, "alpha", fetch=_recorded_openalex, git=_fake_git)
    assert path == repo / "tools" / "alpha.profile.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["measured_on"] == dt.date.today().isoformat()
    assert data["papers"] == [
        {
            "doi": "10.1234/alpha.2024.1",
            "cited_by_count": 42,
            "source": "https://api.openalex.org/works/doi:10.1234/alpha.2024.1",
        }
    ]
    first = data["components"][0]
    assert (first["name"], first["commits"], first["tags"]) == ("alphalib", 812, 41)
    assert first["source"].startswith("git clone --filter=blob:none https://example.org/alpha/")
    profile = load_profile(repo, "alpha")
    assert profile is not None
    assert profile.components[1].history == HISTORY
    assert profile.papers[0].cited_by_count == 42


def _profile_with_stats(repo: Path) -> Path:
    history = replace(HISTORY, stats=STATS)
    return profile_tool(repo, "alpha", fetch=_recorded_openalex, git=lambda _r, _v: history)


def test_repository_stats_survive_writing_and_reading(repo: Path) -> None:
    _profile_with_stats(repo)
    profile = load_profile(repo, "alpha")
    assert profile is not None
    assert [component.history.stats for component in profile.components] == [STATS, STATS]


@pytest.mark.parametrize(
    ("stored", "expected"),
    [
        ("100", 100.0),
        ('"81.5"', 81.5),
        ("null", None),
        ("true", None),
        ('"n/a"', None),
        ("1" + "0" * 400, None),
        ("NaN", None),
        ("100.5", None),
        ("-1", None),
    ],
)
def test_stored_coverage_must_be_a_percentage(
    repo: Path, stored: str, expected: float | None
) -> None:
    path = _profile_with_stats(repo)
    replace_in(path, '"coverage_percent": 81.5', f'"coverage_percent": {stored}')
    profile = load_profile(repo, "alpha")
    assert profile is not None
    stats = profile.components[0].history.stats
    assert stats is not None
    assert stats.coverage_percent == expected


def test_unexpected_openalex_response_is_reported(repo: Path) -> None:
    with pytest.raises(QpdaError, match="missing key 'cited_by_count'"):
        profile_tool(repo, "alpha", fetch=lambda url: {"id": url}, git=_fake_git)


def test_missing_and_invalid_profiles(repo: Path) -> None:
    assert load_profile(repo, "beta") is None
    (repo / "tools" / "beta.profile.json").write_text("{", encoding="utf-8")
    with pytest.raises(QpdaError, match="invalid JSON"):
        load_profile(repo, "beta")


def test_openalex_url_quotes_the_doi() -> None:
    assert openalex_url("10.1002/(SICI)1097") == (
        "https://api.openalex.org/works/doi:10.1002/%28SICI%291097"
    )


def test_fetch_json_reads_a_url() -> None:
    assert fetch_json(WORK.as_uri()) == json.loads(WORK.read_text(encoding="utf-8"))


def test_fetch_json_reports_failures(tmp_path: Path) -> None:
    with pytest.raises(QpdaError, match=r"missing\.json"):
        fetch_json((tmp_path / "missing.json").as_uri())
    broken = tmp_path / "broken.json"
    broken.write_text("{", encoding="utf-8")
    with pytest.raises(QpdaError, match=r"broken\.json"):
        fetch_json(broken.as_uri())


def _git(repository: Path, *arguments: str, date: str = "2020-01-01T12:00:00") -> None:
    environment = {
        **os.environ,
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_AUTHOR_DATE": date,
        "GIT_COMMITTER_DATE": date,
        "GIT_COMMITTER_NAME": "Committer",
        "GIT_COMMITTER_EMAIL": "committer@example.org",
    }
    subprocess.run(
        ["git", "-C", str(repository), *arguments], check=True, env=environment, capture_output=True
    )


def _commit(repository: Path, author: str, date: str, *trailers: str) -> None:
    _git(
        repository,
        "commit",
        "--allow-empty",
        "-q",
        "-m",
        "\n\n".join((f"work by {author}", *trailers)),
        f"--author={author} <{author.lower()}@example.org>",
        date=date,
    )


@pytest.fixture
def local_repository(tmp_path: Path) -> Path:
    """Return a local git repository: three commits by two authors, tags v1 and v2."""
    repository = tmp_path / "upstream"
    repository.mkdir()
    _git(repository, "init", "-q")
    (repository / "R").mkdir()
    (repository / "R" / "analysis.R").write_text(
        "# A comment\n\nfit <- function(x) x\nplot_it <- function(x) plot(x)\n", encoding="utf-8"
    )
    (repository / "tests").mkdir()
    (repository / "tests" / "test.R").write_text("stopifnot(TRUE)\n", encoding="utf-8")
    (repository / ".github/workflows").mkdir(parents=True)
    (repository / ".github/workflows/check.yml").write_text(
        "steps:\n  - run: Rscript -e 'covr::package_coverage()'\n", encoding="utf-8"
    )
    (repository / "coverage.xml").write_text('<coverage line-rate="0.75"/>', encoding="utf-8")
    _git(repository, "add", ".")
    _commit(repository, "Ada", "2020-01-02T10:00:00")
    _commit(repository, "Bob", "2021-05-06T10:00:00", "Assisted-by: AI coding agent")
    _git(repository, "tag", "v1")
    _commit(repository, "Ada", "2022-07-08T10:00:00", "Co-authored-by: Codex <bot@example.com>")
    _git(repository, "tag", "v2")
    return repository


def test_git_history_stops_at_the_pinned_version(local_repository: Path) -> None:
    history = git_history(str(local_repository), "v1")
    assert (history.first_commit, history.last_commit) == ("2020-01-02", "2021-05-06")
    assert (history.commits, history.contributors, history.tags) == (2, 2, 1)
    stats = history.stats
    assert stats is not None
    assert (stats.first_ai_date, stats.ai_commits) == ("2021-05-06", 1)
    assert stats.first_ai_revision == stats.revision == stats.last_revision
    assert stats.first_revision != stats.last_revision
    assert stats.source_lines == 2
    assert stats.ci_paths == (".github/workflows/check.yml",)
    assert stats.coverage_configured
    assert (stats.coverage_percent, stats.coverage_source) == (75.0, "coverage.xml")
    assert git_history(str(local_repository), "v2").commits == 3


def test_git_history_reports_unknown_versions(local_repository: Path) -> None:
    with pytest.raises(QpdaError, match=r"git -C .* log .* failed"):
        git_history(str(local_repository), "v9")


def test_coverage_uses_the_successful_job_at_the_exact_pin(
    local_repository: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _git(local_repository, "rm", "coverage.xml")
    _commit(local_repository, "Ada", "2022-07-10T10:00:00")
    revision = subprocess.check_output(
        ["git", "-C", str(local_repository), "rev-parse", "HEAD"], text=True
    ).strip()
    workflow = ".github/workflows/check.yml"
    api = "repos/org/repo/actions"
    responses = {
        f"{api}/runs?head_sha={revision}&status=success&per_page=30": json.dumps(
            {
                "workflow_runs": [
                    {"path": workflow, "head_sha": "c" * 40, "id": 10},
                    {"path": workflow, "head_sha": revision, "id": 20},
                ]
            }
        ),
        f"{api}/runs/20/jobs?per_page=50": json.dumps(
            {
                "jobs": [
                    {
                        "id": 31,
                        "conclusion": "success",
                        "steps": [{"name": "Report coverage", "conclusion": "success"}],
                    }
                ]
            }
        ),
        f"{api}/jobs/31/logs": "2026-12-09T12:00Z TOTAL       800    110    86%\n",
    }

    def github_api(executable: str, endpoint: str) -> str:
        assert executable == "/test/gh"
        return responses[endpoint]

    def git_command(*arguments: str) -> str:
        command = ["git", *arguments]
        if arguments[0] == "clone":
            command[-2] = str(local_repository)
        return subprocess.check_output(command, text=True, stderr=subprocess.DEVNULL)

    def locate(executable: str) -> str:
        assert executable == "gh"
        return "/test/gh"

    def no_codecov(url: str) -> object:
        msg = f"No Codecov report for {url}"
        raise QpdaError(msg)

    monkeypatch.setattr("qpda_partlist_review.profile._git", git_command)
    monkeypatch.setattr("qpda_partlist_review.profile.fetch_json", no_codecov)
    monkeypatch.setattr("qpda_partlist_review.profile.shutil.which", locate)
    monkeypatch.setattr("qpda_partlist_review.profile._gh", github_api)
    stats = git_history("https://github.com/org/repo", revision).stats
    assert stats is not None
    assert (stats.coverage_percent, stats.coverage_source) == (
        86.0,
        "https://github.com/org/repo/actions/runs/20/job/31",
    )


def _pin(repository: Path) -> str:
    """Commit what is staged and return the new revision."""
    _commit(repository, "Ada", "2022-07-10T10:00:00")
    return subprocess.check_output(
        ["git", "-C", str(repository), "rev-parse", "HEAD"], text=True
    ).strip()


def test_git_history_rejects_a_version_without_commits(local_repository: Path) -> None:
    with pytest.raises(QpdaError, match=r"at v2\.\.v1: no commits"):
        git_history(str(local_repository), "v2..v1")


def test_symlinked_files_are_not_read(local_repository: Path) -> None:
    (local_repository / "reports").mkdir()
    (local_repository / "coverage.xml").rename(local_repository / "reports" / "coverage.xml")
    (local_repository / "coverage.xml").symlink_to("reports/coverage.xml")
    (local_repository / "R" / "link.R").symlink_to("analysis.R")
    _git(local_repository, "add", "-A")
    stats = git_history(str(local_repository), _pin(local_repository)).stats
    assert stats is not None
    assert stats.source_lines == 2
    assert (stats.coverage_percent, stats.coverage_source) == (None, None)


@pytest.mark.parametrize(
    "report",
    [
        "<coverage",
        "<coverage/>",
        '<coverage line-rate="high"/>',
        '<coverage line-rate="1.5"/>',
        '<report line-rate="0.5"/>',
    ],
    ids=["not XML", "no line rate", "not a number", "above 100%", "not a coverage report"],
)
def test_unusable_coverage_reports_are_skipped(local_repository: Path, report: str) -> None:
    (local_repository / "coverage.xml").write_text(report, encoding="utf-8")
    (local_repository / "coverage").mkdir()
    (local_repository / "coverage" / "coverage.xml").write_text(
        '<coverage line-rate="0.5"/>', encoding="utf-8"
    )
    _git(local_repository, "add", ".")
    stats = git_history(str(local_repository), _pin(local_repository)).stats
    assert stats is not None
    assert (stats.coverage_percent, stats.coverage_source) == (50.0, "coverage/coverage.xml")


GITHUB = "https://github.com/org/repo"
"""Repository URL that the ``github`` fixture serves from ``local_repository``."""

ACTIONS = "repos/org/repo/actions"
"""GitHub API prefix of the workflow runs of ``GITHUB``."""

PIN = "<revision>"
"""Stands for the pinned revision in the responses given to ``_respond``."""

RUNS = f"{ACTIONS}/runs?head_sha={PIN}&status=success&per_page=30"
"""Endpoint listing the successful workflow runs at the pinned revision."""

CHECK = ".github/workflows/check.yml"
"""The workflow of ``local_repository`` that measures coverage."""

COVERAGE_STEP = {"name": "Report coverage", "conclusion": "success"}
"""A successful job step that measured coverage."""


def _no_codecov(url: str) -> object:
    msg = f"No Codecov report for {url}"
    raise QpdaError(msg)


def _respond(tmp_path: Path, revision: str, responses: dict[str, object]) -> None:
    """Make the fake ``gh`` answer each endpoint with its body, JSON-encoded unless a string."""
    bodies = {
        endpoint: body if isinstance(body, str) else json.dumps(body)
        for endpoint, body in responses.items()
    }
    (tmp_path / "gh.json").write_text(json.dumps(bodies).replace(PIN, revision), "utf-8")


@pytest.fixture
def github(local_repository: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> str:
    """Serve ``local_repository``, without its coverage report, as ``GITHUB``.

    git clones ``GITHUB`` from ``local_repository``; Codecov has no report; a fake ``gh`` first
    on PATH prints the body ``_respond`` gave for ``gh api <endpoint>`` and fails for others.

    Returns:
        The pinned revision.
    """
    _git(local_repository, "rm", "-q", "coverage.xml")
    revision = _pin(local_repository)
    monkeypatch.setenv("GIT_CONFIG_COUNT", "1")
    monkeypatch.setenv("GIT_CONFIG_KEY_0", f"url.{local_repository}.insteadOf")
    monkeypatch.setenv("GIT_CONFIG_VALUE_0", GITHUB)
    answer = "import json, sys; sys.stdout.write(json.load(open(sys.argv[1]))[sys.argv[2]])"
    make_executable(
        tmp_path / "bin",
        "gh",
        f"exec {shlex.quote(sys.executable)} -c {shlex.quote(answer)} "
        f'{shlex.quote(str(tmp_path / "gh.json"))} "$2"',
    )
    monkeypatch.setenv("PATH", f"{tmp_path / 'bin'}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.setattr("qpda_partlist_review.profile.fetch_json", _no_codecov)
    return revision


def test_coverage_from_codecov(github: str, monkeypatch: pytest.MonkeyPatch) -> None:
    def codecov(url: str) -> object:
        assert url == f"https://api.codecov.io/api/v2/github/org/repo/totals/?sha={github}"
        return {"totals": {"coverage": 91.25}}

    monkeypatch.setattr("qpda_partlist_review.profile.fetch_json", codecov)
    stats = git_history(GITHUB, github).stats
    assert stats is not None
    assert (stats.coverage_percent, stats.coverage_source) == (
        91.25,
        f"https://app.codecov.io/gh/org/repo/commit/{github}",
    )


def test_workflow_logs_skip_runs_and_jobs_without_a_figure(
    github: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def codecov_without_figure(url: str) -> object:
        return {"totals": {"coverage": None}, "url": url}

    monkeypatch.setattr("qpda_partlist_review.profile.fetch_json", codecov_without_figure)
    failed_job = {"id": 21, "conclusion": "failure", "steps": [COVERAGE_STEP]}
    skipped_step = {"name": "Coverage", "conclusion": "skipped"}
    _respond(
        tmp_path,
        github,
        {
            RUNS: {
                "workflow_runs": [
                    {"path": ".github/workflows/lint.yml", "head_sha": PIN, "id": 10},
                    {"path": CHECK, "head_sha": PIN, "id": 20},
                    {"path": CHECK, "head_sha": PIN, "id": 30},
                ]
            },
            f"{ACTIONS}/runs/20/jobs?per_page=50": {
                "jobs": [
                    failed_job,
                    {"id": 22, "conclusion": "success"},
                    {"id": 23, "conclusion": "success", "steps": [skipped_step]},
                    {"id": 24, "conclusion": "success", "steps": [COVERAGE_STEP]},
                    {"id": 25, "conclusion": "success", "steps": [COVERAGE_STEP]},
                ]
            },
            f"{ACTIONS}/jobs/24/logs": "All tests passed\n",
            f"{ACTIONS}/jobs/25/logs": "TOTAL    10    0   101%\n",
            f"{ACTIONS}/runs/30/jobs?per_page=50": {
                "jobs": [{"id": 31, "conclusion": "success", "steps": [COVERAGE_STEP]}]
            },
            f"{ACTIONS}/jobs/31/logs": "Coverage: 77.5%\n",
        },
    )
    stats = git_history(GITHUB, github).stats
    assert stats is not None
    assert (stats.coverage_percent, stats.coverage_source) == (
        77.5,
        "https://github.com/org/repo/actions/runs/30/job/31",
    )


@pytest.mark.parametrize(
    "responses",
    [
        {},
        {RUNS: "not JSON"},
        {RUNS: {"runs": []}},
        {RUNS: {"workflow_runs": [{"path": ".github/workflows/lint.yml", "head_sha": PIN}]}},
    ],
    ids=["gh fails", "invalid JSON", "unexpected shape", "no run of a coverage workflow"],
)
def test_workflow_logs_without_a_figure_give_no_coverage(
    github: str, tmp_path: Path, responses: dict[str, object]
) -> None:
    _respond(tmp_path, github, responses)
    stats = git_history(GITHUB, github).stats
    assert stats is not None
    assert stats.coverage_configured
    assert (stats.coverage_percent, stats.coverage_source) == (None, None)


def test_coverage_configured_outside_github_workflows_is_not_looked_up(
    github: str, local_repository: Path
) -> None:
    _git(local_repository, "rm", "-q", CHECK)
    (local_repository / ".gitlab-ci.yml").write_text(
        "test:\n  script: coverage run -m pytest\n", encoding="utf-8"
    )
    _git(local_repository, "add", ".")
    stats = git_history(GITHUB, _pin(local_repository)).stats
    assert stats is not None
    assert (stats.ci_paths, stats.coverage_configured) == ((".gitlab-ci.yml",), True)
    assert (stats.coverage_percent, stats.coverage_source) == (None, None)
