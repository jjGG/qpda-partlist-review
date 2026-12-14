"""Tests for the public facade that the CLI and other code import from."""

from __future__ import annotations

from typing import TYPE_CHECKING

from qpda_partlist_review import api, errors, partlist, publish, runner

if TYPE_CHECKING:
    from pathlib import Path


def test_every_name_in_all_resolves_once() -> None:
    assert [name for name in api.__all__ if not hasattr(api, name)] == []
    assert len(set(api.__all__)) == len(api.__all__)


def test_the_facade_exports_every_name_it_imports() -> None:
    imported = {name for name in vars(api) if not name.startswith("_")} - {"annotations"}
    assert imported == set(api.__all__)


def test_the_facade_re_exports_the_defining_modules_objects() -> None:
    assert api.find_root is partlist.find_root
    assert api.QpdaError is errors.QpdaError
    assert api.serve is publish.serve
    assert api.HARNESSES is runner.HARNESSES


def test_the_facade_finds_and_loads_a_repository(repo: Path) -> None:
    root = api.find_root(repo / "config" / "standards")
    assert root == repo.resolve()
    assert [chapter.id for chapter in api.load_partlist(root).chapters] == ["general", "qp"]
