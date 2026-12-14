"""Tests for the error raised for missing or invalid repository content."""

from __future__ import annotations

import pytest

from qpda_partlist_review.errors import QpdaError


def test_qpda_error_carries_the_message_for_the_user() -> None:
    message = "config/runs.tsv:3: unknown chapter 'nowhere'"
    with pytest.raises(
        QpdaError, match=r"^config/runs\.tsv:3: unknown chapter 'nowhere'$"
    ) as caught:
        raise QpdaError(message)
    assert caught.value.args == (message,)


def test_qpda_error_is_caught_as_an_exception_and_keeps_its_cause() -> None:
    cause = ValueError("bad value")
    message = "config/partlist.yaml: invalid YAML"
    with pytest.raises(Exception, match="invalid YAML") as caught:
        raise QpdaError(message) from cause
    assert isinstance(caught.value, QpdaError)
    assert not isinstance(caught.value, ValueError)
    assert caught.value.__cause__ is cause
