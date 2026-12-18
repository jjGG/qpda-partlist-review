"""Shared catalog invariants for hosted and portable comparisons."""

from __future__ import annotations

import pytest

from qpda_partlist_review.directory import catalog, check_id
from qpda_partlist_review.errors import QpdaError


@pytest.mark.parametrize("name", ["current", "../bad", "@generation", "", "/etc"])
def test_reserved_paths(name: str) -> None:
    with pytest.raises(QpdaError, match="Invalid comparison ID"):
        check_id(name)


def test_empty_catalog_has_no_default() -> None:
    with pytest.raises(QpdaError, match="No published comparisons"):
        catalog("preview", [])
