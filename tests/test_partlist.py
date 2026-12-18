"""Tests for reading the manifest and the tables of chapters, sections, standards and runs."""

from __future__ import annotations

import shutil
from typing import TYPE_CHECKING

import pytest

from qpda_partlist_review.errors import QpdaError
from qpda_partlist_review.partlist import find_root, load_partlist
from support import MEDIAN_ROW, REPO_ROOT, median_row, replace_in

if TYPE_CHECKING:
    from pathlib import Path


def test_load_partlist_reads_chapters_runs_and_features(repo: Path) -> None:
    partlist = load_partlist(repo)
    assert [chapter.id for chapter in partlist.chapters] == ["general", "qp"]
    assert partlist.run_ids() == ("general", "normalisation", "ui")
    normalisation = partlist.run("normalisation")
    assert (normalisation.chapter.id, normalisation.section_ids()) == ("qp", ("QP1",))
    assert normalisation.standard_codes() == ("QP1.0", "QP1.1", "QP1.2", "QP1.3")
    raw = normalisation.standards()[2]
    assert (raw.section, raw.path(), raw.line()) == ("QP1", "config/standards/qp.md", 13)
    assert raw.label == "Retention of unnormalised values"
    choice, median = normalisation.features()
    assert (choice.prepaired_row, median.prepaired_row) == ("Normalisation method choice", None)
    assert partlist.run("ui").features() == ()
    assert partlist.chapter("qp").sections[1].title == "UI"
    assert partlist.standards_source.files == ("standards/general.Rmd",)
    assert [table.name for table in partlist.tables] == [
        "chapters",
        "sections",
        "standards",
        "runs",
        "run_sections",
        "features",
        "feature_terms",
        "sets",
        "set_tools",
        "set_chapters",
        "set_features",
    ]


def test_real_partlist_is_valid() -> None:
    partlist = load_partlist(REPO_ROOT)
    assert [chapter.id for chapter in partlist.chapters] == [
        "general",
        "eda",
        "regression",
        "unsupervised",
        "qp",
        "sp",
    ]
    assert (len(partlist.sections()), len(partlist.standards()), len(partlist.runs)) == (42, 220, 9)
    assert [len(run.standards()) for run in partlist.runs] == [35, 33, 34, 48, 33, 5, 7, 4, 21]
    assert [len(run.features()) for run in partlist.runs] == [0, 0, 0, 0, 0, 51, 33, 17, 0]


def test_chapter_short_titles_spell_out_their_names() -> None:
    """Tabs and headings show the short title, so it must not be an abbreviation like EDA or QP."""
    titles = [chapter.short_title for chapter in load_partlist(REPO_ROOT).chapters]
    assert titles == [
        "General",
        "Exploratory Data Analysis",
        "Regression",
        "Unsupervised Learning",
        "Quantitative Proteomics",
        "Software Packaging",
    ]
    assert not [title for title in titles if title.isupper()]


def test_software_packaging_run_covers_the_whole_chapter() -> None:
    partlist = load_partlist(REPO_ROOT)
    run = partlist.run("sp")
    assert run.sections == partlist.chapter("sp").sections
    assert run.standard_codes() == tuple(
        f"SP{section}.{number}" for section in range(1, 8) for number in range(3)
    )


def test_feature_metadata_resolves_to_the_pinned_catalog() -> None:
    partlist = load_partlist(REPO_ROOT)
    feature = next(f for f in partlist.run("data_preparation").features() if f.id == "maxlfq")
    assert (
        feature.description
        == "Summarises peptide intensities into protein abundances using MaxLFQ."
    )
    (ref,) = feature.psi_terms
    assert ref.relation == "exact"
    assert ref.term.label == "MaxLFQ"
    assert ref.term.parents == "UserAppliedAggregation"
    assert ref.term.psi_ms_relation == "related"


def test_feature_rows_carry_a_class_caution_and_references(repo: Path) -> None:
    replace_in(
        repo / "config/features.tsv",
        MEDIAN_ROW,
        median_row("disputed", "Assumes few changes.", "10.1/x; 10.1/y"),
    )
    choice, median = load_partlist(repo).run("normalisation").features()
    assert (choice.id, choice.feature_class, choice.caution) == (
        "normalisation_choice",
        "standard",
        None,
    )
    assert choice.references == ()
    assert (median.feature_class, median.caution) == ("disputed", "Assumes few changes.")
    assert median.references == ("10.1/x", "10.1/y")


@pytest.mark.parametrize(
    ("feature_class", "caution", "message"),
    [
        ("risky", "", r"features\.tsv:3: CHECK constraint failed: class IN"),
        ("unsafe", "", r"features\.tsv:3: CHECK constraint failed: \(class = 'standard'\)"),
        ("standard", "Use with care.", r"CHECK constraint failed: \(class = 'standard'\)"),
    ],
)
def test_invalid_feature_class_is_rejected(
    repo: Path, feature_class: str, caution: str, message: str
) -> None:
    replace_in(repo / "config/features.tsv", MEDIAN_ROW, median_row(feature_class, caution, ""))
    with pytest.raises(QpdaError, match=message):
        load_partlist(repo)


@pytest.mark.parametrize(
    ("file", "old", "new", "message"),
    [
        ("sources.yaml", "schema: 4", "schema: 3", "unsupported schema 3"),
        ("sources.yaml", "schema: 4", "schema: one", "expected an integer"),
        (
            "chapters.tsv",
            "qp\tQPDA",
            "general\tQPDA",
            r"chapters\.tsv:3: UNIQUE constraint failed: chapters\.id",
        ),
        ("chapters.tsv", "\tQP\tQP\t", "\tQP\tG\t", "UNIQUE constraint failed: chapters.prefix"),
        ("chapters.tsv", "\tQPDA\tconfig", "\tCRAN\tconfig", "CHECK constraint failed: source IN"),
        (
            "sections.tsv",
            "QP2\tqp\tUI",
            "QP2\tqp\t",
            r"sections\.tsv:4: NOT NULL constraint failed: sections\.title",
        ),
        (
            "sections.tsv",
            "QP2\tqp",
            "QP2\tnowhere",
            r"sections\.tsv:4: chapter 'nowhere' is not in chapters",
        ),
        (
            "standards.tsv",
            "QP1.1\tQP1",
            "QP1.0\tQP1",
            r"standards\.tsv:5: UNIQUE constraint failed: standards\.code",
        ),
        (
            "standards.tsv",
            "config/standards/general.md#L8",
            "",
            r"standards\.tsv:3: NOT NULL constraint failed: standards\.location",
        ),
        (
            "standards.tsv",
            "QP2.0\tQP2",
            "QP2.0\tQP1",
            r"standards\.tsv:8: QP2\.0 is not a standard of section QP1",
        ),
        ("runs.tsv", "ui\tqp", "ui\tnowhere", r"runs\.tsv:4: chapter 'nowhere' is not in chapters"),
        (
            "run_sections.tsv",
            "ui\tQP2",
            "general\tQP2",
            r"run_sections\.tsv:4: section QP2 is in chapter qp, not in run general's chapter",
        ),
        (
            "run_sections.tsv",
            "ui\tQP2",
            "normalisation\tQP1",
            "UNIQUE constraint failed: run_sections",
        ),
        ("run_sections.tsv", "ui\tQP2\n", "", r"sections\.tsv:4: section QP2 is in no run"),
        (
            "features.tsv",
            "\tmedian centring\t",
            "\tchoice among several normalisation methods\t",
            "UNIQUE constraint failed: features.section, features.label",
        ),
        (
            "features.tsv",
            "median_centring\t",
            "normalisation_choice\t",
            "UNIQUE constraint failed: features.id",
        ),
        (
            "features.tsv",
            "QP1\tmedian_centring",
            "QP9\tmedian_centring",
            r"features\.tsv:3: section 'QP9' is not in sections",
        ),
        (
            "features.tsv",
            "QP1\tmedian_centring\tmedian centring",
            "QP1\tmedian_centring\t",
            "NOT NULL constraint failed: features.label",
        ),
        (
            "features.tsv",
            "section\tid\t",
            "section\tkey\t",
            "expected the tab-separated columns section, id",
        ),
        (
            "features.tsv",
            MEDIAN_ROW,
            "\tmedian centring\t\tstandard",
            r"features\.tsv:3: expected 8 cells, found 5",
        ),
    ],
)
def test_invalid_partlist_is_rejected(
    repo: Path, file: str, old: str, new: str, message: str
) -> None:
    replace_in(repo / "config" / file, old, new)
    with pytest.raises(QpdaError, match=message):
        load_partlist(repo)


def test_a_feature_cannot_link_to_an_unknown_snapshot(repo: Path) -> None:
    with (repo / "config/feature_terms.tsv").open("a", encoding="utf-8") as stream:
        stream.write("median_centring\tmissing-snapshot\tmissing-term\texact\n")
    with pytest.raises(QpdaError, match="unknown vocabulary snapshot 'missing-snapshot'"):
        load_partlist(repo)


@pytest.mark.parametrize(
    ("old", "new", "message"),
    [
        (
            "R8Y2pCA0SWM8tL7WuES2vzl",
            "missing-term",
            "unknown term 'missing-term' in 'psi-quant-overlap'",
        ),
        ("maxlfq\t", "nowhere\t", r"feature_terms\.tsv:\d+: feature 'nowhere' is not in features"),
        (
            "R8Y2pCA0SWM8tL7WuES2vzl\texact",
            "R8Y2pCA0SWM8tL7WuES2vzl\tsame",
            "CHECK constraint failed: relation IN",
        ),
    ],
)
def test_invalid_feature_term_link_is_rejected(
    tmp_path: Path, old: str, new: str, message: str
) -> None:
    shutil.copytree(REPO_ROOT / "config", tmp_path / "config")
    replace_in(tmp_path / "config/feature_terms.tsv", old, new)
    with pytest.raises(QpdaError, match=message):
        load_partlist(tmp_path)


def test_a_feature_links_each_term_once(tmp_path: Path) -> None:
    shutil.copytree(REPO_ROOT / "config", tmp_path / "config")
    terms = tmp_path / "config/feature_terms.tsv"
    content = terms.read_text(encoding="utf-8")
    maxlfq = next(line for line in content.splitlines() if line.startswith("maxlfq\t"))
    terms.write_text(f"{content}{maxlfq}\n", encoding="utf-8")
    with pytest.raises(QpdaError, match="UNIQUE constraint failed: feature_terms"):
        load_partlist(tmp_path)


def test_unknown_run_names_the_known_runs(repo: Path) -> None:
    with pytest.raises(QpdaError, match=r"unknown run 'io'.*general, normalisation, ui"):
        load_partlist(repo).run("io")


def test_unknown_chapter_names_the_known_chapters(repo: Path) -> None:
    partlist = load_partlist(repo)
    assert partlist.chapter("qp").title == "QPDA standards (synthetic)"
    with pytest.raises(
        QpdaError, match=r"unknown chapter 'eda'; config/chapters\.tsv has: general, qp"
    ):
        partlist.chapter("eda")


def test_feature_labels_must_not_repeat_within_a_run(repo: Path) -> None:
    with (repo / "config/features.tsv").open("a", encoding="utf-8") as stream:
        stream.write("QP2\tui_median\tmedian centring\t\tstandard\t\t\t\n")
    replace_in(repo / "config/run_sections.tsv", "ui\tQP2", "normalisation\tQP2")
    with pytest.raises(QpdaError, match=r"runs\.tsv:3: feature labels repeat.*median centring"):
        load_partlist(repo)


def test_find_root_walks_up_to_sources_file(repo: Path) -> None:
    for nested in (repo / "reviews" / "alpha", repo / "config"):
        assert find_root(nested) == repo.resolve()


def test_find_root_fails_without_sources_file(tmp_path: Path) -> None:
    with pytest.raises(QpdaError, match=r"no config/sources\.yaml .*pass --root"):
        find_root(tmp_path)


def test_missing_sources_file_is_reported(tmp_path: Path) -> None:
    with pytest.raises(QpdaError, match=r"config/sources\.yaml: file not found"):
        load_partlist(tmp_path)


def test_sources_must_be_a_mapping(repo: Path) -> None:
    (repo / "config/sources.yaml").write_text("- a list\n", encoding="utf-8")
    with pytest.raises(QpdaError, match="expected a mapping"):
        load_partlist(repo)


def test_runs_table_controls_run_order(repo: Path) -> None:
    runs = repo / "config/runs.tsv"
    header, general, normalisation, ui = runs.read_text(encoding="utf-8").splitlines()
    runs.write_text(f"{header}\n{ui}\n{normalisation}\n{general}\n", encoding="utf-8")
    assert load_partlist(repo).run_ids() == ("ui", "normalisation", "general")


@pytest.mark.parametrize("name", ["schema.sql", "run_sections.tsv"])
def test_missing_schema_or_table_is_reported(repo: Path, name: str) -> None:
    (repo / "config" / name).unlink()
    with pytest.raises(QpdaError, match=rf"{name.replace('.', r'\.')}: file not found"):
        load_partlist(repo)
