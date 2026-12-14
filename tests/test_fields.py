"""Tests for the typed accessors of parsed YAML documents and tab-separated tables."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from qpda_partlist_review.errors import QpdaError
from qpda_partlist_review.fields import flag, items, mappings, parse_yaml, read_yaml, texts

if TYPE_CHECKING:
    from pathlib import Path


def test_read_yaml_parses_a_file(tmp_path: Path) -> None:
    path = tmp_path / "doc.yaml"
    path.write_text("name: alpha\nlist: [1, 2]\n", encoding="utf-8")
    assert read_yaml(path) == {"name": "alpha", "list": [1, 2]}


def test_read_yaml_rejects_a_missing_file(tmp_path: Path) -> None:
    with pytest.raises(QpdaError, match=r"absent\.yaml: file not found"):
        read_yaml(tmp_path / "absent.yaml")


def test_parse_yaml_names_the_place_of_invalid_yaml() -> None:
    with pytest.raises(QpdaError, match=r"^front matter: invalid YAML: ") as caught:
        parse_yaml("key: [unclosed", "front matter")
    assert caught.value.__cause__ is not None


def test_flag_returns_a_boolean() -> None:
    assert flag({"dirty": True}, "dirty", "run.json") is True
    assert flag({"dirty": False}, "dirty", "run.json") is False


@pytest.mark.parametrize(
    ("data", "message"),
    [
        ({"dirty": "yes"}, r"^run\.json\.dirty: expected true or false, got 'yes'$"),
        ({"dirty": 1}, r"^run\.json\.dirty: expected true or false, got 1$"),
        ({}, r"^run\.json: missing key 'dirty'$"),
    ],
)
def test_flag_rejects_anything_but_true_or_false(data: dict[str, object], message: str) -> None:
    with pytest.raises(QpdaError, match=message):
        flag(data, "dirty", "run.json")


def test_items_reads_null_and_an_absent_optional_key_as_empty() -> None:
    assert items({"tags": None}, "tags", "tool.yaml") == []
    assert items({}, "tags", "tool.yaml", optional=True) == []
    assert items({"tags": ["a", 1]}, "tags", "tool.yaml") == ["a", 1]


def test_items_rejects_a_value_that_is_not_a_list() -> None:
    with pytest.raises(QpdaError, match=r"^tool\.yaml\.tags: expected a list, got 'a'$"):
        items({"tags": "a"}, "tags", "tool.yaml")


def test_mappings_labels_each_entry_with_its_index() -> None:
    entries = mappings({"repos": [{"url": "u"}, {"url": "v"}]}, "repos", "tool.yaml")
    assert entries == [({"url": "u"}, "tool.yaml.repos[0]"), ({"url": "v"}, "tool.yaml.repos[1]")]
    with pytest.raises(QpdaError, match=r"^tool\.yaml\.repos\[1\]: expected a mapping, got 'v'$"):
        mappings({"repos": [{"url": "u"}, "v"]}, "repos", "tool.yaml")


def test_texts_returns_strings_and_names_the_first_other_value() -> None:
    assert texts({"files": ["a.Rmd", "b.Rmd"]}, "files", "partlist.yaml") == ("a.Rmd", "b.Rmd")
    with pytest.raises(QpdaError, match=r"^partlist\.yaml\.files\[1\]: expected a string, got 2$"):
        texts({"files": ["a.Rmd", 2, None]}, "files", "partlist.yaml")
