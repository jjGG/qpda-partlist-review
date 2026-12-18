"""Independent feature discovery, validation, preservation and publication."""

from __future__ import annotations

import hashlib
import json
import os
import shlex
import shutil
import subprocess
import sys
from importlib.util import find_spec
from pathlib import Path
from zipfile import ZipFile

import jsonschema
import pytest

from qpda_partlist_review.cli import main
from qpda_partlist_review.errors import QpdaError
from qpda_partlist_review.export import export_data
from qpda_partlist_review.feature_checks import resolve_check
from qpda_partlist_review.features import Scan, scan_task, validate_scan
from qpda_partlist_review.portable import release_tools
from qpda_partlist_review.rounds import load_round
from qpda_partlist_review.runner import RunRequest, check_draft, run
from qpda_partlist_review.site import stage_site
from qpda_partlist_review.snapshot import write_snapshot
from qpda_partlist_review.workflow import feature_adversary_targets, feature_targets
from support import ALPHA_RUN, FAKE_HARNESS, REPO_ROOT, make_executable, replace_in

PREFIX = "https://example.org/alpha/alphalib/blob/a1b2c3d4e5f60718293a4b5c6d7e8f9012345678/"
CODE = PREFIX + "R/normalise.R#L1"
DOC = PREFIX + "README.md#L1-L2"
LIBRARY = f"| alphalib | R | library | clear - exported | normalise | {CODE} |"
APP = f"| alphaapp | R | library | unclear - missing docs | | {DOC} |"
CLI = f"| alphalib | R | CLI | clear - example | command | {DOC} |"
FOUND = f"| normalisation_choice | found | normalise | median by default | {CODE} {DOC} |"
ABSENT = "| median_centring | not found | | | Searched R and man for median and centring |"
PROPOSAL = f"| Scale rows | input | normalise | {CODE} {DOC} | none |"


def test_consolidation_keeps_original_claims_and_rejects_changed_exports(tmp_path: Path) -> None:
    script = REPO_ROOT / "scripts/feature_consolidation/consolidate.py"
    site = tmp_path / "build/site"
    (site / "sets/current").mkdir(parents=True)
    (tmp_path / "config").mkdir()
    catalog = tmp_path / "config/features.tsv"
    catalog.write_text("id\tlabel\tdescription\n")
    entries: list[dict[str, str]] = []
    for group, tool, label in [
        ("data_import", "apb2", "rule_catalog_discovery"),
        ("qpda", "proteobridge", "Rule-catalogue discovery of packaged vendor conversions"),
        ("ropensci_stats", "alpha", "An <example>"),
    ]:
        report = tmp_path / "output" / group / "features.md"
        report.parent.mkdir(parents=True)
        report.write_text(label)
        row = {"label": label, "scope": tool, "call": "f()", "evidence": CODE, "difference": "none"}
        scan: dict[str, object] = {
            "set_id": group,
            "tool": tool,
            "label": "reviewer",
            "report": report.name,
            "tables": {"new_features": [row]},
        }
        if group == "data_import":
            check = report.with_name("adversary.md")
            check.write_text("A static check")
            verdict = {
                "verdict": "contradicted",
                "reason": "A <gap>",
                "correction": "No CSV",
                "evidence": CODE,
            }
            scan["adversaries"] = [
                {"label": "qwen", "report": check.name, "verdicts": {"new_features:1": verdict}}
            ]
        folder = f"sets/{group}/"
        export = site / folder / "data/qpdac.json"
        export.parent.mkdir(parents=True)
        export.write_text(json.dumps({"feature_scans": [scan]}))
        digest = hashlib.sha256(export.read_bytes()).hexdigest()
        entries.append({"id": group, "folder": folder, "sha256": digest})
    (site / "sets/current/catalog.json").write_text(json.dumps({"sets": entries}))
    command = [sys.executable, str(script)]
    subprocess.run(command, cwd=tmp_path, check=True)
    draft = tmp_path / "build/feature-draft.html"
    html = draft.read_text()
    assert "3 proposals · 2 draft groups" in html
    assert "Discover packaged conversion rules" in html
    assert "rule_catalog_discovery" in html
    assert "An &lt;example&gt;" in html
    assert html.count("Saved report</a>") == 3
    assert 'data-verdict="contradicted"' in html
    assert 'data-relationship="cross-model"' in html
    assert html.count('data-verdict="unchecked"') == 2
    assert "A &lt;gap&gt;" in html
    assert "No CSV" in html
    assert catalog.read_text() == "id\tlabel\tdescription\n"
    (site / "sets/qpda/data/qpdac.json").write_text("{}")
    failed = subprocess.run(command, cwd=tmp_path, capture_output=True, text=True, check=False)
    assert failed.returncode != 0
    assert "Export checksum mismatch for qpda" in failed.stderr
    assert draft.read_text() == html


def _answer(task: Scan, findings: str, proposal: str = PROPOSAL) -> str:
    template = "## public_api\n" + task.prompt.split("## public_api\n")[1]
    return (
        template.replace("\n\n## features", f"\n{LIBRARY}\n{APP}\n{CLI}\n\n## features").replace(
            "\n\n## new_features", f"{findings}\n\n## new_features"
        )
        + proposal
        + "\n"
    )


@pytest.fixture
def scan(repo: Path, verified: None) -> Scan:
    folder = repo / "skills/qpdac-feature-scan"
    shutil.copytree(REPO_ROOT / "skills/qpdac-feature-scan", folder)
    shutil.copy(REPO_ROOT / "prompts/qpda/feature_scan.md", repo / "prompts")
    (repo / "clones/alpha/alphalib/README.md").write_text("Example\nnormalise()\n")
    return scan_task(repo, "qpda", "alpha")


def test_scope_and_language(repo: Path, scan: Scan) -> None:
    assert "# Feature scan for alpha\n\n## public_api\n" in scan.prompt
    assert "### R\n" in scan.prompt
    assert "### Python" not in scan.prompt
    assert "# Standards" not in scan.prompt
    assert "normalisation_choice:" in scan.prompt
    beta = scan_task(repo, "qpda", "beta")
    assert "### Python" in beta.prompt
    assert "### R\n" not in beta.prompt
    replace_in(repo / "tools/alpha.yaml", "language: R", "language: Python")
    prompt = scan_task(repo, "qpda", "alpha").prompt
    assert "### Python" in prompt
    assert "### R\n" in prompt
    with pytest.raises(QpdaError, match="not a member"):
        scan_task(repo, "qpda", "missing")
    with pytest.raises(QpdaError, match="Choose one"):
        scan_task(repo, "all", "alpha")
    (repo / "reviews/round.json").unlink()
    with pytest.raises(QpdaError, match="Unresolved"):
        scan_task(repo, "qpda", "alpha")


@pytest.mark.parametrize(
    "title",
    [
        "# Feature scan for alpha",
        "# ProteoPy — Proteomics downstream analysis comparison",
        "# plater — Scientific data import comparison scan",
        "# Scientific data import comparison: APB2 vs peer-reviewed importers",
    ],
)
def test_optional_scan_title_preserves_tables(repo: Path, scan: Scan, title: str) -> None:
    path = repo / "features.md"
    body = _answer(scan, f"\n{FOUND}\n{ABSENT}")
    path.write_text(body)
    expected = validate_scan(scan, path, repo / "clones/alpha")
    path.write_text(f"{title}\n\n{body}")
    assert validate_scan(scan, path, repo / "clones/alpha") == expected


@pytest.mark.parametrize(
    "headers",
    [
        ["features", "public_api", "new_features"],
        ["public_api", "features"],
        ["public_api", "features", "features", "new_features"],
    ],
)
def test_title_does_not_change_required_sections(
    repo: Path, scan: Scan, headers: list[str]
) -> None:
    path = repo / "features.md"
    path.write_text("# Feature scan for alpha\n" + "".join(f"## {name}\n" for name in headers))
    with pytest.raises(QpdaError, match=r"expected .* in order"):
        validate_scan(scan, path)


def test_discovery_and_catalogue_revision(repo: Path, scan: Scan, tmp_path: Path) -> None:
    links = repo / "config/set_features.tsv"
    links.write_text("set_id\ttool\tfeature\n")
    blank = scan_task(repo, "qpda", "alpha")
    assert "(none)" in blank.prompt
    assert blank.folder != scan.folder
    output = tmp_path / "features.md"
    output.write_text(_answer(blank, ""))
    assert validate_scan(blank, output)["new_features"][0]["label"] == "Scale rows"
    with (repo / "config/features.tsv").open("a") as table:
        table.write("\tscale_rows\tScale rows\tScale each row\tstandard\t\t\t\n")
    with links.open("a") as table:
        table.write("qpda\tbeta\tscale_rows\n")
    assert scan_task(repo, "qpda", "alpha").folder == blank.folder
    assert "scale_rows:" in scan_task(repo, "qpda", "beta").prompt


@pytest.mark.parametrize(
    ("old", "new", "message"),
    [
        ("## features", "## standards", "expected"),
        ("| ID |", "| Name |", "header"),
        (FOUND, "| bad |", "invalid features"),
        (LIBRARY + "\n", "", "Missing library"),
        ("alphalib | R", "missing | R", "Invalid interface"),
        ("normalisation_choice", "other", "feature IDs"),
        ("normalisation_choice", "median_centring", "duplicate"),
        ("found | normalise", "found | ", "missing entry"),
        ("Scale rows", "Median centring", "duplicate"),
        ("Scale rows", "", "incomplete proposal"),
        (CODE + " " + DOC, CODE, "Expected 2"),
        (CODE, "https://example.org/other#L1", "Invalid pinned"),
        (CODE, PREFIX + "../escape#L1", "Invalid pinned"),
        (CODE, PREFIX + "missing#L1", "Invalid pinned"),
        (CODE, PREFIX + "R/normalise.R#L2", "Invalid pinned"),
        (CODE, PREFIX + "R/normalise.R#L2-L1", "Invalid pinned"),
        (ABSENT, "| median_centring | unclear | | | |", "missing entry"),
        (ABSENT, "| median_centring | not found | | | |", "missing entry"),
    ],
)
def test_invalid_answer(repo: Path, scan: Scan, old: str, new: str, message: str) -> None:
    path = repo / "features.md"
    body = _answer(scan, f"\n{FOUND}\n{ABSENT}").replace(old, new)
    path.write_text(f"# Feature scan for alpha\n\n{body}")
    with pytest.raises(QpdaError, match=message):
        validate_scan(scan, path, repo / "clones/alpha")


def test_uncertain_evidence(repo: Path, scan: Scan) -> None:
    path = repo / "features.md"
    unclear = f"| median_centring | unclear | | partial support | {CODE} |"
    path.write_text(_answer(scan, f"\n{FOUND}\n{unclear}", ""))
    assert validate_scan(scan, path)["features"][1]["status"] == "unclear"


def test_report_with_markdown_title_notes_and_escaped_pipe(repo: Path, scan: Scan) -> None:
    path = repo / "features.md"
    report = _answer(scan, f"\n{FOUND}\n{ABSENT}")
    report = report.replace("## features\n", "## features\n\n").replace(
        "## new_features", "Search note after the findings.\n\n## new_features"
    )
    report = report.replace(" | library | ", " | Library | ").replace("median by default", r"A\|B")
    path.write_text(f"# Feature scan\n\nScope note before the tables.\n\n{report}")
    rows = validate_scan(scan, path)
    assert rows["public_api"][0]["interface"] == "library"
    assert rows["public_api"][2]["interface"] == "CLI"
    assert rows["features"][0]["note"] == "A|B"


@pytest.fixture
def answer(repo: Path, scan: Scan, fake_bin: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    path = repo / "example.md"
    body = _answer(scan, f"\n{FOUND}\n{ABSENT}")
    path.write_text(f"# Feature scan for alpha\n\n{body}")
    monkeypatch.setenv("FAKE_REPORT", str(path))
    monkeypatch.setenv("FAKE_REPORT_NAME", "features.md")
    return path


@pytest.mark.usefixtures("answer")
def test_independent_scan(
    repo: Path, scan: Scan, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    base = ["--root", str(repo)]
    assert main([*base, "render-prompt", "alpha", "features"]) == 0
    assert capsys.readouterr().out == scan.prompt
    before = export_data(repo)
    config = {
        "tools": ["alpha"],
        "models": [{"harness": "claude-code", "model": "claude-opus-4-1"}],
    }
    targets = feature_targets(repo, config)
    assert len(targets) == 1
    folder = repo / scan.folder / ALPHA_RUN.name
    folder.mkdir(parents=True)
    (folder / "session.jsonl").write_text("interrupted")
    assert feature_targets(repo, config) == targets
    assert (
        main(
            [
                *base,
                "run",
                "alpha",
                "features",
                "--harness",
                "claude-code",
                "--model",
                "claude-opus-4-1",
                "--workdir-base",
                str(tmp_path),
            ]
        )
        == 0
    )
    assert not feature_targets(repo, config)
    after = export_data(repo)
    for k in ["reviews", "scores", "issues"]:
        assert before[k] == after[k]
    jsonschema.validate(
        json.loads(json.dumps(after)),
        json.loads((REPO_ROOT / "schema/qpdac.schema.json").read_text()),
    )
    path = folder.relative_to(repo) / "features.md"
    assert "    # Feature scan for alpha" in (stage_site(repo) / path).read_text()
    with ZipFile(write_snapshot(repo, tmp_path / "archive")) as archive:
        assert path.as_posix() in archive.namelist()
        assert "Alpha suite" in release_tools(archive)
    who = load_round(repo).reviewers[ALPHA_RUN.name]
    replace_in(folder / "prompt.md", "Scan alpha", "Scan beta")
    with pytest.raises(QpdaError, match="prompt mismatch"):
        scan.read(folder, who)
    (folder / "run.json").unlink()
    with pytest.raises(QpdaError, match="mismatched scan"):
        scan.read(folder, who)


@pytest.mark.usefixtures("answer")
def test_wrong_prompt_is_never_complete(
    repo: Path, scan: Scan, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("FAKE_PROMPT", "other")
    with pytest.raises(QpdaError, match="session does not match"):
        run(
            repo,
            RunRequest(
                "alpha",
                "features",
                "claude-code",
                "claude-opus-4-1",
                workdir_base=tmp_path,
                scan_set="qpda",
            ),
        )
    assert not (repo / scan.folder / ALPHA_RUN.name / "run.json").exists()
    with pytest.raises(QpdaError, match="cannot check"):
        run(
            repo,
            RunRequest("alpha", "features", "pi", "demo/test", kind="adversary", scan_set="qpda"),
        )


@pytest.mark.usefixtures("answer")
def test_snakemake_feature_stage_only(
    repo: Path, scan: Scan, monkeypatch: pytest.MonkeyPatch
) -> None:

    if find_spec("snakemake") is None:
        pytest.skip("requires the workflow group")
    shutil.copy(REPO_ROOT / "workflow.smk", repo)
    (repo / ".venv").symlink_to(Path(sys.executable).parent.parent)
    rounds = (repo / "reviews").rename(repo / "round")
    (repo / "reviews").symlink_to(rounds)
    grid = repo / "config/review-grid.yaml"
    replace_in(grid, "tools: all", "tools: [alpha]")
    with grid.open("a") as settings:
        settings.write("pi_agent_dir: ~/.pi/agent\n")
    monkeypatch.setenv("HARNESSES", "[claude-code]")
    baseline = {p: p.read_bytes() for p in rounds.rglob("*") if p.is_file()}
    args = ["--root", str(repo), "grid", "features", "--set", "qpda"]
    assert main(args) == 0
    record = repo / scan.folder / ALPHA_RUN.name / "run.json"
    first = record.stat().st_mtime_ns
    assert main(args) == 0
    assert record.stat().st_mtime_ns == first
    record.unlink()
    assert main(args) == 0
    assert record.is_file()
    assert all(path.read_bytes() == value for path, value in baseline.items())


@pytest.mark.parametrize(
    ("comparison", "tool", "feature", "capability", "call", "links"),
    [
        (
            "data_import",
            "apb2",
            "writes_result_sidecar",
            "Write an adjacent JSON description",
            "apb2.api.write_parsed_levels",
            ("src/apb2/parserV2/parse_quant/io/formats.py#L152-L163", "README.md#L146-L160"),
        ),
        (
            "data_import",
            "plater",
            "read_many",
            "Combine files with plate identifiers",
            "read_plates",
            ("R/read_plates.R#L46-L71", "man/read_plates.Rd#L23-L27"),
        ),
        (
            "ropensci_stats",
            "prolfqua_r",
            "nested_f",
            "Ordinary and moderated nested-model F-tests",
            "nested_model_test",
            ("R/tidyMS_nested_model_test.R#L318-L342", "man/nested_model_test.Rd#L6-L19"),
        ),
    ],
)
def test_discover_then_check_the_same_capability(
    tmp_path: Path,
    comparison: str,
    tool: str,
    feature: str,
    capability: str,
    call: str,
    links: tuple[str, str],
) -> None:
    """Replay the worked examples without installing packages or calling models."""
    for name in ("tools", "skills", "prompts"):
        (tmp_path / name).symlink_to(REPO_ROOT / name)
    config = tmp_path / "config"
    shutil.copytree(REPO_ROOT / "config", config)
    # Start from an empty catalogue even after a worked example becomes a real seed.
    for name in ("features.tsv", "feature_terms.tsv", "set_features.tsv"):
        table_path = config / name
        table_path.write_text(table_path.read_text().splitlines()[0] + "\n")
    blank = scan_task(tmp_path, comparison, tool)
    assert f"# Feature scan for {tool}\n\n## public_api\n" in blank.prompt
    assert not blank.rows
    assert feature not in blank.prompt
    pin = blank.pins[0]
    prefix = f"{pin.repository}/blob/{pin.commit}/"
    code, docs = links
    evidence = f"{prefix}{code} {prefix}{docs}"
    api = (
        f"| {pin.name} | {blank.entry.components[0].language} | library | "
        f"clear - documented | {call} | {prefix}{docs} |"
    )
    report = tmp_path / "features.md"

    def submit(task: Scan, findings: str, proposal: str) -> None:
        body = _answer(task, findings, proposal).replace(f"{LIBRARY}\n{APP}\n{CLI}", api)
        report.write_text(body)

    submit(blank, "", f"| {capability} | output | {call} | {evidence} | none |")
    assert len(validate_scan(blank, report)["new_features"]) == 1
    with (config / "features.tsv").open("a") as table:
        table.write(f"\t{feature}\t{capability}\t\tstandard\t\t\t\n")
    with (config / "set_features.tsv").open("a") as table:
        table.write(f"{comparison}\t\t{feature}\n")
    checked = scan_task(tmp_path, comparison, tool)
    assert f"- {feature}:" in checked.prompt
    submit(checked, f"\n| {feature} | found | {call} | supported | {evidence} |", "")
    assert validate_scan(checked, report)["features"][0]["id"] == feature


def test_check_draft_repairs_multiple_citations_before_submission(
    repo: Path,
    scan: Scan,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    result = run(
        repo,
        RunRequest(
            "alpha",
            "features",
            "pi",
            "demo/test",
            workdir_base=tmp_path,
            scan_set="qpda",
            execute=False,
        ),
    )
    assert "qpdac check-draft" in scan.prompt
    monkeypatch.chdir(result.run_dir)
    report = result.run_dir / "features.md"
    good = _answer(scan, f"\n{FOUND}\n{ABSENT}")
    bad = good.replace(FOUND, FOUND.replace(CODE, "Implementation: " + CODE + "-L45"))
    bad = bad.replace(PROPOSAL, PROPOSAL.replace(DOC, DOC.split("#")[0]))
    report.write_text(bad)
    assert main(["check-draft"]) == 2
    errors = capsys.readouterr().err
    assert "normalisation_choice" in errors
    assert "Implementation:" in errors
    assert "line 45" in errors
    assert "Scale rows" in errors
    assert report.read_text() == bad
    report.write_text(good)
    assert main(["check-draft"]) == 0
    assert "features.md passed" in capsys.readouterr().out
    assert not (repo / scan.folder).exists()


@pytest.mark.parametrize("break_after_check", [False, True])
def test_agent_checks_then_repairs_in_one_session(
    repo: Path,
    answer: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    break_after_check: bool,
) -> None:
    """Use the installed command from the actual harness cwd without an activated venv."""
    binary = tmp_path / "bin"
    monkeypatch.setenv("PATH", os.pathsep.join([str(binary), os.defpath]))
    program = f"""set -eu
if [ "$1" = --version ]; then echo 1.8.0; exit 0; fi
sed 's/normalise.R#L1/normalise.R#L1-L90/g' "$FAKE_REPORT" > features.md
if qpdac check-draft 2> errors.txt; then exit 1; fi
grep -q 'line 90' errors.txt
{shlex.quote(sys.executable)} {shlex.quote(str(FAKE_HARNESS))} pi "$@"
qpdac check-draft
"""
    if break_after_check:
        program += 'echo "broken" > features.md\n'
    make_executable(binary, "pi", program)
    request = RunRequest(
        "alpha", "features", "pi", "demo/test", workdir_base=tmp_path, scan_set="qpda"
    )
    if break_after_check:
        with pytest.raises(QpdaError, match=r"expected .* in order"):
            run(repo, request)
    else:
        result = run(repo, request)
        assert result.destination is not None
        assert (result.destination / "features.md").read_text() == answer.read_text()
        assert not (result.destination / ".qpdac-draft.json").exists()


def _configure_checker(repo: Path, label: str) -> None:
    with (repo / "config/review-grid.yaml").open("a") as f:
        f.write(f"\nfeature_adversary: {label}\n")
    skill = "skills/qpdac-feature-adversary"
    shutil.copytree(REPO_ROOT / skill, repo / skill)
    shutil.copy(REPO_ROOT / "prompts/qpda/feature_adversary.md", repo / "prompts")
    (repo / "prompts/qpda").mkdir()
    for name in ["feature_scan.md", "feature_adversary.md"]:
        shutil.copy(repo / "prompts" / name, repo / "prompts/qpda")


def test_feature_adversary(
    repo: Path,
    answer: Path,
    scan: Scan,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    label = "pi-anthropic-claude-sonnet-4-5"
    model = "anthropic/claude-sonnet-4-5"
    config = {
        "tools": ["alpha"],
        "models": [{"harness": "pi", "model": model}],
        "feature_adversary": label,
    }
    _configure_checker(repo, label)
    assert not feature_adversary_targets(repo, config)
    run(
        repo,
        RunRequest(
            "alpha",
            "features",
            "claude-code",
            "claude-opus-4-1",
            scan_set="qpda",
            workdir_base=tmp_path,
        ),
    )
    report = repo / scan.folder / ALPHA_RUN.name / "features.md"
    before = export_data(repo)
    assert len(feature_adversary_targets(repo, config)) == 1
    assert not feature_adversary_targets(repo, config | {"harnesses": ["codex"]})
    args = ["--root", str(repo), "render-prompt", "alpha", "features", "--kind", "adversary"]
    assert main(args) != 0
    assert main([*args, "--report", str(report)]) == 0
    assert "Check all 6 claims" in capsys.readouterr().out
    with pytest.raises(QpdaError, match="configured"):
        resolve_check(repo, scan, report, ALPHA_RUN.name)
    with pytest.raises(QpdaError, match="Expected"):
        resolve_check(repo, scan, answer, label)
    task = resolve_check(repo, scan, report, label)
    shutil.rmtree(repo / "prompts/qpda")
    assert resolve_check(repo, scan, report, label) == task
    assert not task.saved(repo)
    valid = "".join(
        json.dumps(
            {
                "claim": key,
                "verdict": "confirmed",
                "reason": "Source agrees",
                "correction": "",
                "evidence": CODE,
            }
        )
        + "\n"
        for key in task.claims
    )
    answer.write_text(valid)
    monkeypatch.setenv("FAKE_REPORT_NAME", "adversary.md")
    request = RunRequest(
        "alpha",
        "features",
        "pi",
        model,
        scan_set="qpda",
        kind="adversary",
        report=report,
        workdir_base=tmp_path,
    )
    result = run(repo, request)
    assert "--no-builtin-tools" in result.command
    assert check_draft(result.run_dir).name == "adversary.md"
    assert not feature_adversary_targets(repo, config)
    after = export_data(repo)
    assert after["scores"] == before["scores"]
    jsonschema.validate(
        json.loads(json.dumps(after)),
        json.loads((REPO_ROOT / "schema/qpdac.schema.json").read_text()),
    )
    check = task.saved(repo)[0]
    assert len(check.verdicts) == 6
    assert (stage_site(repo) / check.structural).is_file()
    with ZipFile(write_snapshot(repo, tmp_path / "archive")) as archive:
        assert check.report in archive.namelist()
        assert check.structural in archive.namelist()
    path = repo / check.structural
    raw = path.read_bytes()
    path.write_text("{}")
    assert not task.saved(repo)
    path.write_bytes(raw)
    (repo / check.report).write_text("bad")
    assert not task.saved(repo)
    assert len(feature_adversary_targets(repo, config)) == 1
    previous = report.read_text()
    report.write_text(previous + "\n")
    assert resolve_check(repo, scan, report, label).folder != task.folder
