"""The catalog contract shared by published sites and the standard-library ZIP viewer."""

from __future__ import annotations

import hashlib
import json
import re
from typing import TYPE_CHECKING

from qpda_partlist_review.errors import QpdaError

if TYPE_CHECKING:
    from qpda_partlist_review.export import Json

CATALOG_FORMAT = 1
WEB_FORMATS = (10, 11)
CATALOG = "sets/current/catalog.json"


def require(condition: bool, message: str) -> None:
    """Reject an invalid candidate before it can affect publication."""
    if not condition:
        raise QpdaError(message)


def check_id(name: str) -> None:
    """Keep aliases inside the sets directory, separate from the active pointer."""
    require(
        bool(re.fullmatch("[a-z][a-z0-9_-]*", name)) and name != "current",
        f"Invalid comparison ID {name!r}",
    )


def inventory_digest(files: dict[str, str]) -> str:
    """Identify the files backing a comparison by their checksums."""
    return hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest()


def catalog(generation: str, entries: list[Json]) -> Json:
    """Keep the default first, regardless of when each set was refreshed."""
    require(bool(entries), "No published comparisons. Run qpdac build-site first.")
    return {
        "format": CATALOG_FORMAT,
        "generation": generation,
        "default": entries[0]["id"],
        "sets": entries,
    }
