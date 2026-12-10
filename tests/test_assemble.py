"""Tests for assembling the comparison from the fixture reviews."""

from __future__ import annotations

import shutil
from pathlib import Path
from textwrap import dedent

import pytest

from qpda_partlist_review.assemble import assemble, comparison_pages, short_name, tab_anchor
from qpda_partlist_review.errors import QpdaError
from qpda_partlist_review.profile import GitHistory, RepositoryStats, profile_tool
from support import ALPHA_RUN, BETA_RUN, CODEX_RUN, replace_in


def _profile_alpha(repo: Path) -> None:
    stats = RepositoryStats(
        revision="a" * 40,
        first_revision="b" * 40,
        last_revision="a" * 40,
        first_ai_date="2026-01-01",
        first_ai_revision="c" * 40,
        ai_commits=4,
        source_lines=2345,
        ci_paths=(".github/workflows/check.yml",),
        coverage_configured=True,
        coverage_percent=83.0,
    )
    history = GitHistory("2019-03-01", "2026-11-30", 812, 9, 41, stats)
    profile_tool(repo, "alpha", fetch=lambda url: {"cited_by_count": 42}, git=lambda r, v: history)


def _review_details(text: str) -> str:
    return dedent(text.split('=== "Review details"\n\n', 1)[1])


ALPHA_EVIDENCE = (
    "https://example.org/alpha/alphalib/blob/a1b2c3d4e5f60718293a4b5c6d7e8f9012345678/R/normalise.R"
)
BETA_EVIDENCE = "https://example.org/beta/betapy/blob/b2c3d4e5f60718293a4b5c6d7e8f901234567890/betapy/normalize.py"


def test_comparison_starts_with_profiles_then_part_tabs(repo: Path) -> None:
    _profile_alpha(repo)
    text, overview = comparison_pages(repo)
    assert text.startswith(
        '---\ntitle: "Quantitative Proteomics Downstream Analysis Comparison (QPDAC)"\nhide:\n  - navigation'
    )
    assert (
        "each model's own answer links to its report, in this order: 1. claude-opus-4-1, "
        "2. gpt-6.2-sol, 3. claude-sonnet-4-5."
    ) in text
    assert '??? note "How to read the tables"' in text
    assert text.index('=== "Repository stats"') < text.index('=== "Normalisation"')
    assert (
        text.index('=== "Normalisation"')
        < text.index('=== "UI"')
        < text.index('=== "Review details"')
    )
    assert '=== "Tool configurations"' not in text
    details = _review_details(text)
    assert details.startswith("## Reports\n")
    assert '??? note "Reasons"' not in details
    assert details.index("## Reports") < details.index("## Defects noticed")
    for heading in ("Reports", "Defects noticed"):
        assert f"\n## {heading}\n" not in text
    assert (
        "| Alpha suite | [alphalib](https://example.org/alpha/alphalib) | 2019-03-01 | 2026-11-30 "
        "| 812 | 9 | 41 | 2026-01-01 (4 attributed) | 2,345 | 1 | 83% |" in text
    )
    assert "| Beta | [betapy](https://example.org/beta/betapy) | — | — | — | — |" in text
    assert "Paper citations" not in text
    assert "## Paper citations" not in overview
    all_models = overview.split('=== "All models"\n\n')[1].split("\n=== ")[0]
    assert all_models.splitlines()[0].endswith("| Cited by |")
    assert '| [42](https://doi.org/10.1234/alpha.2024.1 "10.1234/alpha.2024.1") |' in all_models
    assert all_models.splitlines()[3].endswith("| — |")  # beta: no profile, no citations
    assert "beta not profiled" in text
    assert (
        '=== "UI"\n\n'
        "    | Criterion | Alpha suite | Beta |\n"
        "    | --- | --- | --- |\n"
        "    | [**Reuse of interface settings** (`UI-REP-EXPORT`)](docs/criteria.md#ui) (candidate) | — | — |\n\n"
        "    No feature rows." in text
    )


def test_reports_are_listed_with_their_adversary_reviews(repo: Path) -> None:
    text = _review_details(assemble(repo).read_text(encoding="utf-8"))
    assert "| Tool | Part | Review by | Harness | Checked by |" in text
    assert (
        f"| alpha | Normalisation | [claude-opus-4-1]({ALPHA_RUN.as_posix()}/report.md) "
        f"| claude-code 2.1.309 | [claude-sonnet-4-5]({ALPHA_RUN.as_posix()}/adversary/"
        "pi-anthropic-claude-sonnet-4-5/adversary.md): 1 of 3 verdicts disputed, "
        "1 false feature claim, 1 unchecked feature |"
    ) in text
    assert f"| [gpt-6.2-sol]({CODEX_RUN.as_posix()}/report.md) | codex 0.174.0 | none yet |" in text


def _head(kind: str, agreement: str, title: str, text: str) -> str:
    return (
        f'<span class="qpda-consensus" data-kind="{kind}" data-agreement="{agreement}" '
        f'title="{title}">{text}</span>'
    )


def _runs(*entries: str, separator: str = " ") -> str:
    return f'<span class="qpda-runs">{separator.join(entries)}</span>'


OPUS, GPT, SONNET = (' "claude-opus-4-1"', ' "gpt-6.2-sol"', ' "claude-sonnet-4-5"')


def test_feature_cells_list_each_run_with_a_link_to_the_code(repo: Path) -> None:
    text = assemble(repo).read_text(encoding="utf-8")
    codex = f"{CODEX_RUN.as_posix()}/report.md"
    assert "| Feature | Alpha suite | Beta |" in text
    split = _head("split", "split", "2 models: 1 found, 1 ?", "split <small>found 1 · ? 1</small>")
    assert (
        f"| choice among several normalisation methods | {split}"
        + _runs(
            f"[normalise]({ALPHA_EVIDENCE}#L1-L50{OPUS})", f"[?]({codex}{GPT})", "—", separator="; "
        )
        + " |"
    ) in text
    found = _head("found", "all", "1 model: 1 found", "found <small>1/1</small>")
    assert (
        f"| {found}"
        + _runs("—", "—", f"[normalize]({BETA_EVIDENCE}#L12-L18{SONNET})", separator="; ")
        + " |\n"
    ) in text


def test_consensus_needs_a_majority(repo: Path) -> None:
    replace_in(repo / CODEX_RUN / "report.md", 'verdict: "✓"', 'verdict: "✗"')
    text = assemble(repo).read_text(encoding="utf-8")
    assert _head("not-met", "most", "2 models: 1 ✓, 1 ✗", "✗ <small>1/2</small>") not in text
    assert _head("split", "split", "2 models: 1 ✓, 1 ✗", "split <small>✓ 1 · ✗ 1</small>") in text


def test_proposed_feature_rows_are_folded_below_the_table(repo: Path) -> None:
    text = assemble(repo).read_text(encoding="utf-8")
    tab = dedent(text.split('=== "Normalisation"\n\n')[1].split('=== "UI"')[0])
    assert (
        '??? note "Feature rows proposed by the reviews: 1"\n\n'
        "    | Proposed feature (new) | Alpha suite | Beta |\n"
        "    | --- | --- | --- |\n"
        "    | robust z-score | "
        + _head("found", "all", "1 model: 1 found", "found <small>1/1</small>")
        + _runs(f"[normalise]({ALPHA_EVIDENCE}#L30-L40{OPUS})†", "—", "—", separator="; ")
        + " | — |"
    ) in tab


def test_verdicts_link_to_their_reports_in_a_fixed_order(repo: Path) -> None:
    text = assemble(repo).read_text(encoding="utf-8")
    tab = dedent(text.split('=== "Normalisation"\n\n')[1].split('=== "UI"')[0])
    claude, codex, beta = (
        f"{run.as_posix()}/report.md" for run in (ALPHA_RUN, CODEX_RUN, BETA_RUN)
    )
    met_all = _head("met", "all", "2 models: 2 ✓", "✓ <small>2/2</small>")
    not_met_one = _head("not-met", "all", "1 model: 1 ✗", "✗ <small>1/1</small>")
    split = _head("split", "split", "2 models: 1 ✗, 1 ✓", "split <small>✗ 1 · ✓ 1</small>")
    met_one = _head("met", "all", "1 model: 1 ✓", "✓ <small>1/1</small>")
    not_claimed = _head("not-claimed", "all", "2 models: 2 n/c", "n/c <small>2/2</small>")
    table = (
        "| Criterion | Alpha suite | Beta |\n"
        "| --- | --- | --- |\n"
        "| [**Normalisation method documentation** (`NRM-STD-DOC`)](docs/criteria.md#normalisation) "
        f"| {met_all}{_runs(f'[✓]({claude}{OPUS})', f'[✓]({codex}{GPT})', '—')} "
        f"| {not_met_one}{_runs('—', '—', f'[✗]({beta}{SONNET})')} |\n"
        "| [**Retention of unnormalised values** (`NRM-PRV-RAW`)](docs/criteria.md#normalisation) "
        f"| {split}{_runs(f'[✗]({claude}{OPUS})†', f'[✓]({codex}{GPT})', '—')} "
        f"| {met_one}{_runs('—', '—', f'[✓]({beta}{SONNET})')} |\n"
        "| [**Calibration and reporting of uncertainty** (`NRM-UNC-REPORT`)](docs/criteria.md#normalisation) (candidate) "
        f"| {not_claimed}{_runs(f'[n/c]({claude}{OPUS})', f'[n/c]({codex}{GPT})', '—')} | — |\n"
    )
    assert table in tab


def test_reasons_are_listed_per_part(repo: Path) -> None:
    text = assemble(repo).read_text(encoding="utf-8")
    tab = dedent(text.split('=== "Normalisation"\n\n')[1].split('=== "UI"')[0])
    reason_block = tab.split('??? note "Reasons"\n\n', 1)[1].split("\n\n", 1)[0]
    reasons = dedent(reason_block).splitlines()
    assert text.count('??? note "Reasons"') == 1
    claude = f"[claude-opus-4-1]({ALPHA_RUN.as_posix()}/report.md)"
    codex = f"[gpt-6.2-sol]({CODEX_RUN.as_posix()}/report.md)"
    beta = f"[claude-sonnet-4-5]({BETA_RUN.as_posix()}/report.md)"
    assert reasons[:4] == [
        f"- NRM-STD-DOC, alpha, {claude}: ✓ Each method cites a primary reference. See 1.",
        f"- NRM-STD-DOC, alpha, {codex}: ✓ The vignette cites a reference per method. See 1.",
        f"- NRM-STD-DOC, beta, {beta}: ✗ No reference for the median method | other. See 1.",
        f"- NRM-PRV-RAW, alpha, {claude}: ✗† Raw values are overwritten. See 2.",
    ]
    assert reasons[-1] == (
        f"- NRM-UNC-REPORT, alpha, {codex}: not claimed "
        "No uncertainty is reported for normalisation. See 3."
    )
    assert len(reasons) == 8


def test_runs_without_verdicts_have_no_reasons(repo: Path) -> None:
    for run in (ALPHA_RUN, CODEX_RUN, BETA_RUN):
        report = repo / run / "report.md"
        content = report.read_text(encoding="utf-8")
        head, tail = content.split("  verdicts:\n", 1)
        report.write_text(head + "  verdicts: []\n  dropped:\n" + tail, encoding="utf-8")
    text = assemble(repo).read_text(encoding="utf-8")
    assert (
        "| [**Normalisation method documentation** (`NRM-STD-DOC`)](docs/criteria.md#normalisation) | — | — |"
        in text
    )
    assert '??? note "Reasons"' not in text


def test_defects_are_listed_in_a_final_section(repo: Path) -> None:
    text = _review_details(assemble(repo).read_text(encoding="utf-8"))
    section = text.split("## Defects noticed\n", 1)[1]
    codex = f"[codex/gpt-6.2-sol]({CODEX_RUN.as_posix()}/report.md)"
    assert section.split("### ", 1)[1].strip().splitlines() == [
        "alpha",
        "",
        f'- Normalisation, {codex}: normalise(method = "median") drops samples that are all NA '
        "without a warning ([evidence](https://example.org/alpha/alphalib/blob/"
        "a1b2c3d4e5f60718293a4b5c6d7e8f9012345678/R/normalise.R#L12-L14))",
        f"- Normalisation, {codex}: The documented default method differs from the one in the "
        "code (evidence: Rscript -e 'formals(alphalib::normalise)$method' prints \"mean\")",
    ]
    assert "defect" not in text.split("## Defects noticed", 1)[0].lower()


def test_pipes_in_cells_are_escaped(repo: Path) -> None:
    replace_in(repo / BETA_RUN / "report.md", 'normalize(method="median")', '"median | mean"')
    assert rf"; [median \| mean]({BETA_EVIDENCE}#L12-L18{SONNET})</span> |" in assemble(
        repo
    ).read_text(encoding="utf-8")


def test_repository_without_reviews(repo: Path) -> None:
    shutil.rmtree(repo / "reviews")
    text = assemble(repo).read_text(encoding="utf-8")
    assert "\n\nNo reviews yet.\n\n??? note" in text
    assert (
        "| [**Normalisation method documentation** (`NRM-STD-DOC`)](docs/criteria.md#normalisation) | — | — |"
        in text
    )
    assert "| median centring | — | — |" in text
    details = _review_details(text)
    assert "## Reports\n\nNo reviews yet." in details
    assert details.endswith("\n\nNone noticed.\n")


@pytest.mark.parametrize(
    ("implementation", "name"),
    [
        ("impute_from_model() with group means", "impute_from_model()"),
        ("DataSet.preprocess(imputation = 'knn') via Preprocess._imputation", "DataSet.preprocess"),
        ('impute.counts(method = "missForest" | "kNN")', "impute.counts"),
        ("alphastats.loader.DIANNLoader (report.pg_matrix.tsv)", "alphastats.loader.DIANNLoader"),
        ('normalization = "quantile" (sklearn QuantileTransformer)', "normalization"),
        ("double imputation; randomize.missing.values(group.column)", "randomize.missing.values"),
        ("console script `alphastats gui` (alphastats.gui.gui.run)", "alphastats.gui.gui.run"),
        ("LFQData$remove_decoys() drops decoys", "LFQData$remove_decoys()"),
        (
            "Docker image ftwkoopmans/msdap installs msdap_1.2.3.tar.gz",
            "Docker image ftwkoopmans/msdap…",
        ),
        ("Streamlit Results page", "Streamlit Results page"),
        ('"quoted_name" then plain words', '"quoted_name" then plain words'),
        ("x == y and limma::lmFit", "limma::lmFit"),
    ],
)
def test_short_name(implementation: str, name: str) -> None:
    assert short_name(implementation) == name


@pytest.mark.parametrize(
    ("title", "anchor"),
    [
        ("Missing values", "missing-values"),
        ("Technical-effect correction", "technical-effect-correction"),
        ("MS-DAP", "ms-dap"),
        ("prolfqua + prolfquapp", "prolfqua--prolfquapp"),
        ("gpt-6.2-sol", "gpt-62-sol"),
    ],
)
def test_tab_anchor_matches_the_ids_pymdownx_gives_tabs(title: str, anchor: str) -> None:
    assert tab_anchor(title) == anchor


def test_link_text_is_escaped(repo: Path) -> None:
    replace_in(repo / BETA_RUN / "report.md", 'normalize(method="median")', "'[a] $1 or $2 x'")
    text = assemble(repo).read_text(encoding="utf-8")
    assert rf"; [\[a\] $1 or $2 x]({BETA_EVIDENCE}#L12-L18{SONNET})</span> |" in text


def test_misfiled_report_is_rejected(repo: Path) -> None:
    misfiled = repo / "reviews" / "beta" / "normalisation" / "claude-code-x"
    shutil.copytree(repo / ALPHA_RUN, misfiled)
    with pytest.raises(QpdaError, match="reports on alpha/normalisation but is filed under beta"):
        assemble(repo)


def test_reviews_need_a_tool_entry(repo: Path) -> None:
    (repo / "tools" / "beta.yaml").unlink()
    with pytest.raises(QpdaError, match="reviews of beta have no tool entry"):
        assemble(repo)


def test_archived_tools_are_excluded_from_the_comparison(repo: Path) -> None:
    archived = repo / "tools/archived"
    archived.mkdir()
    (repo / "tools/beta.yaml").rename(archived / "beta.yaml")
    text = assemble(repo).read_text(encoding="utf-8")
    assert "| Criterion | Alpha suite |" in text
    assert "| Beta |" not in text
    assert "claude-sonnet-4-5." not in text.split('??? note "How to read the tables"')[0]
