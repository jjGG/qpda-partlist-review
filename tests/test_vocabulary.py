"""Tests for loading the checksum-pinned PSI term snapshots and resolving feature terms."""

from __future__ import annotations

from hashlib import sha256
from pathlib import Path

import pytest

from qpda_partlist_review.errors import QpdaError
from qpda_partlist_review.vocabulary import TERM_FIELDS, Term, load_vocabularies, term_reference

HEADER = "\t".join(TERM_FIELDS)
"""Header row of a vocabulary snapshot."""

INTENSITY = "PQ:1\tintensity\tquantity\t\tsignal\tA measured value.\texact\tMS:1\tintensity"
"""A complete term row."""

TABLE = f"{HEADER}\n{INTENSITY}\n"
"""A snapshot with one term."""


def _declare(tmp_path: Path, table: str) -> dict[str, object]:
    """Write ``table`` as ``vocabularies/terms.tsv`` and return a declaration pinning it."""
    folder = tmp_path / "vocabularies"
    folder.mkdir(exist_ok=True)
    (folder / "terms.tsv").write_text(table, encoding="utf-8")
    return {
        "id": "terms",
        "title": "Terms",
        "path": "vocabularies/terms.tsv",
        "source_url": "https://example.org/terms.tsv",
        "sha256": sha256(table.encode("utf-8")).hexdigest(),
    }


def _load(tmp_path: Path, declaration: dict[str, object]) -> object:
    """Load ``declaration`` as the only vocabulary of a manifest in ``tmp_path``."""
    return load_vocabularies({"vocabularies": [declaration]}, tmp_path / "partlist.yaml")


def test_load_vocabularies_reads_a_pinned_snapshot(tmp_path: Path) -> None:
    manifest = tmp_path / "partlist.yaml"
    vocabularies = load_vocabularies({"vocabularies": [_declare(tmp_path, TABLE)]}, manifest)
    vocabulary = vocabularies["terms"]
    assert (vocabulary.title, vocabulary.path) == ("Terms", Path("vocabularies/terms.tsv"))
    assert vocabulary.source_url == "https://example.org/terms.tsv"
    assert vocabulary.terms == {
        "PQ:1": Term(
            "PQ:1",
            "intensity",
            "quantity",
            "",
            "signal",
            "A measured value.",
            "exact",
            "MS:1",
            "intensity",
        )
    }
    reference = term_reference(
        {"snapshot": "terms", "term_id": "PQ:1", "relation": "narrower"}, "row 2", vocabularies
    )
    assert (reference.snapshot, reference.term.label, reference.relation) == (
        "terms",
        "intensity",
        "narrower",
    )


def test_a_manifest_without_vocabularies_has_none(tmp_path: Path) -> None:
    assert load_vocabularies({}, tmp_path / "partlist.yaml") == {}


def test_a_feature_term_needs_a_known_relation(tmp_path: Path) -> None:
    vocabularies = load_vocabularies(
        {"vocabularies": [_declare(tmp_path, TABLE)]}, tmp_path / "partlist.yaml"
    )
    link = {"snapshot": "terms", "term_id": "PQ:1", "relation": "same"}
    with pytest.raises(QpdaError, match=r'^row 2: relation: "same" is not one of "exact"'):
        term_reference(link, "row 2", vocabularies)


@pytest.mark.parametrize(
    ("key", "value", "message"),
    [
        ("path", "../terms.tsv", r"\[0\]\.path: expected a TSV under the manifest directory$"),
        ("path", "vocabularies/terms.csv", r"\.path: expected a TSV under the manifest directory$"),
        ("path", "vocabularies/absent.tsv", r"absent\.tsv: file not found$"),
        ("sha256", "0" * 64, r"terms\.tsv: vocabulary SHA-256 does not match the manifest$"),
        ("source_url", "http://example.org/terms.tsv", r"\.source_url: expected an HTTPS URL$"),
        ("source_url", "https:terms.tsv", r"\.source_url: expected an HTTPS URL$"),
    ],
)
def test_an_invalid_declaration_is_rejected(
    tmp_path: Path, key: str, value: str, message: str
) -> None:
    declaration = _declare(tmp_path, TABLE)
    declaration[key] = value
    with pytest.raises(QpdaError, match=message):
        _load(tmp_path, declaration)


@pytest.mark.parametrize(
    ("table", "message"),
    [
        (
            TABLE.replace("\tRelation", ""),
            r"terms\.tsv: missing vocabulary columns: Relation$",
        ),
        ("", r"terms\.tsv: missing vocabulary columns: PSI-MS anchor ID, PSI-MS anchor label, "),
        (
            f"{HEADER}\n{INTENSITY}\nPQ:2\t\tquantity\n",
            r"terms\.tsv:3: missing label or missing/duplicate term ID$",
        ),
        (
            f"{HEADER}\n\tunnamed\n",
            r"terms\.tsv:2: missing label or missing/duplicate term ID$",
        ),
        (
            f"{HEADER}\n{INTENSITY}\n{INTENSITY}\n",
            r"terms\.tsv:3: missing label or missing/duplicate term ID$",
        ),
    ],
)
def test_an_invalid_snapshot_is_rejected(tmp_path: Path, table: str, message: str) -> None:
    with pytest.raises(QpdaError, match=message):
        _load(tmp_path, _declare(tmp_path, table))
