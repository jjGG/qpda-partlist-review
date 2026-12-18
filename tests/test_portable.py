"""The data archive stays separate from the runnable viewer."""

from __future__ import annotations

import hashlib
import json
import queue
import re
import threading
from contextlib import contextmanager
from functools import partial
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from typing import TYPE_CHECKING, override
from zipfile import ZipFile

import jsonschema
import pytest

from qpda_partlist_review import portable
from qpda_partlist_review.directory import CATALOG
from qpda_partlist_review.errors import QpdaError
from qpda_partlist_review.portable import release_tools, serve_archives
from qpda_partlist_review.publish import publish_site
from support import REPO_ROOT

if TYPE_CHECKING:
    from collections.abc import Generator
    from pathlib import Path


def _archive(
    path: Path, version: int, tool: str = "beta", *, day: int = 14, imported: str = "imports"
) -> Path:
    data = {
        "format": version,
        "title": "Multiple tools",
        "build": {"generated": f"2026-12-{day:02}T20:39:23Z"},
        "tools": [{"id": "alpha", "title": "Alpha"}, {"id": "beta", "title": "Beta"}],
        "sets": [
            {"id": "qpda", "title": "QPDA", "members": [{"tool": "alpha"}], "is_default": True},
            {"id": imported, "title": "Import", "members": [{"tool": "beta"}, {"tool": "shared"}]},
            {
                "id": "stats",
                "title": "Statistics",
                "members": [{"tool": "gamma"}, {"tool": "shared"}],
            },
        ],
    }
    with ZipFile(path, "w") as archive:
        archive.writestr("qpdac.json", json.dumps(data))
        archive.writestr(f"reviews/{tool}/run/model/report.md", f"<script>test</script> {day}")
        archive.writestr(f"reviews/{tool}/run/model/prompt.md", "The original prompt")
        archive.writestr(f"reviews/{tool}/run/model/session.jsonl", "{}\n")
        archive.writestr(f"reviews/{tool}/run/model/adversary/check/adversary.md", "A check")
        archive.writestr("../private.txt", "never expose")
        archive.writestr("assets/extra.js", "never serve user-supplied scripts")
    return path


def test_release_tools_come_from_archived_reports(tmp_path: Path) -> None:
    with ZipFile(_archive(tmp_path / "data.zip", 10)) as archive:
        assert release_tools(archive) == ["Beta"]


def test_zip_contains_the_launcher_and_both_viewers_without_data(repo: Path) -> None:
    (repo / "docs/site").mkdir(parents=True)
    (repo / "docs/site/index.html").write_text("Docs", encoding="utf-8")
    site = publish_site(repo, repo / "site")
    other = publish_site(repo, repo / "other")
    assert (site / "qpdac-viewer.zip").read_bytes() == (other / "qpdac-viewer.zip").read_bytes()
    with ZipFile(site / "qpdac-viewer.zip") as archive:
        names = archive.namelist()
        assert "__main__.py" in names
        assert "qpda_partlist_review/directory.py" in names
        for version in ("web", "format-1"):
            assert f"qpda_partlist_review/viewer/{version}/index.html" in names
        assert not any(n.endswith(("qpdac.json", ".jsonl", ".zip", ".env")) for n in names)


@contextmanager
def _server(monkeypatch: pytest.MonkeyPatch, *paths: Path) -> Generator[int]:
    ready: queue.Queue[ThreadingHTTPServer] = queue.Queue()

    class TestServer(ThreadingHTTPServer):
        @override
        def serve_forever(self, poll_interval: float = 0.5) -> None:
            ready.put(self)
            super().serve_forever(0.01)
            raise KeyboardInterrupt

    monkeypatch.setattr(portable, "ThreadingHTTPServer", TestServer)
    thread = threading.Thread(target=serve_archives, args=(paths, 0), daemon=True)
    thread.start()
    server = ready.get(timeout=5)

    try:
        assert server.server_address[0] == "127.0.0.1"
        yield server.server_port
    finally:
        server.shutdown()
        thread.join(timeout=5)
    assert not thread.is_alive()


def _get(port: int, url: str, status: int = 200) -> bytes:
    connection = HTTPConnection("127.0.0.1", port, timeout=5)
    try:
        connection.request("GET", url)
        response = connection.getresponse()
        assert response.status == status
        return response.read()
    finally:
        connection.close()


def test_local_viewer_serves_each_release_and_its_own_evidence(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    old = _archive(tmp_path / "qpda-release-1-date.zip", 1)
    current = _archive(tmp_path / "current.zip", 10)
    both = _archive(tmp_path / "both.zip", 10)
    with ZipFile(both, "a") as archive:
        archive.writestr("reviews/alpha/run/model/report.md", "Alpha review")

    with _server(monkeypatch, old, current, both) as port:
        get = partial(_get, port)
        assert b"Release 1" in get("/releases/")
        assert b"Multiple tools" in get("/releases/")
        assert b"qpdac-9UexGa6z.js" in get("/1/")
        assert b'href="/">Home</a>' in get("/1/")
        assert b"qpdac-9UexGa6z.js" not in get("/2/")
        assert get("/") == get("/2/")
        assert [row["id"] for row in json.loads(get("/" + CATALOG))["sets"]] == ["imports"]
        for index in (1, 2):
            for asset in re.findall(r'\./assets/[^"]+', get(f"/{index}/").decode()):
                assert get(f"/{index}/{asset[2:]}")
        assert json.loads(get("/1/data/qpdac.json"))["format"] == 1
        with ZipFile(current) as archive:
            assert get("/2/data/qpdac.json") == archive.read("qpdac.json")
        assert b"adversary.md" in get("/2/reports/")
        base = "/2/docs/reviews/beta/run/model/"
        assert b"&lt;script&gt;" in get(base + "report/")
        assert get(base + "prompt.txt") == b"The original prompt"
        assert get(base + "session.jsonl") == b"{}\n"
        assert b"A check" in get(base + "adversary/check/adversary/")
        get("/2/docs/", 302)
        get("/2/assets/extra.js", 404)
        get("/private.txt", 404)
        assert not (tmp_path / "private.txt").exists()
        get("/sets/imports/docs/", 302)
        get("/sets/imports/assets/extra.js", 404)
        get("/sets/qpda/data/qpdac.json", 404)
        get("/sets/imports/../private.txt", 404)


@pytest.mark.parametrize("count", [1, 2, 3])
def test_home_catalog_lists_only_loaded_sets_in_registry_order(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, count: int
) -> None:
    paths = [
        _archive(tmp_path / "stats.zip", 11, "gamma"),
        _archive(tmp_path / "imports.zip", 10),
        _archive(tmp_path / "qpda.zip", 11, "alpha"),
    ][:count]
    with _server(monkeypatch, *paths) as port:
        get = partial(_get, port)
        shell = get("/")
        assert b"<qpdac-app data-local data-viewer>" in shell
        for asset in re.findall(r'\./assets/[^"]+', shell.decode()):
            assert get(asset[1:])
        index = json.loads(get("/" + CATALOG))
        jsonschema.validate(
            index, json.loads((REPO_ROOT / "schema/catalog.schema.json").read_bytes())
        )
        expected = ["qpda", "imports", "stats"][-count:]
        assert index["default"] == expected[0]
        assert [row["id"] for row in index["sets"]] == expected
        for row, path in zip(index["sets"], reversed(paths), strict=True):
            base = "/" + row["folder"]
            with ZipFile(path) as archive:
                raw = archive.read("qpdac.json")
            assert get(base + "data/qpdac.json") == raw
            assert row["sha256"] == hashlib.sha256(raw).hexdigest()
            assert row["format"] == json.loads(raw)["format"]
            assert row["release"] is None
            assert b"adversary.md" in get(base + "reports/")
        for position in range(1, count + 1):
            assert json.loads(get(f"/{position}/{CATALOG}")) == index


def test_newest_per_comparison_and_pinned_older_release(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    latest = _archive(tmp_path / "imports-release-3-date.zip", 11, day=16)
    other = _archive(tmp_path / "qpda.zip", 10, "alpha")
    earlier = _archive(tmp_path / "imports-release-1-date.zip", 10, day=10)
    same_day = _archive(tmp_path / "imports-release-2-date.zip", 10, day=16)
    with _server(monkeypatch, latest, other, earlier, same_day) as port:
        get = partial(_get, port)
        assert b'href="/3/#/overview?set=imports"' in get("/releases/")
        current = json.loads(get("/" + CATALOG))
        pinned = json.loads(get("/3/" + CATALOG))
        assert [r["id"] for r in current["sets"]] == ["qpda", "imports"]
        assert [r["id"] for r in pinned["sets"]] == ["qpda", "imports"]
        assert pinned["sets"][0] == current["sets"][0]
        assert current["sets"][1]["release"] == 3
        assert pinned["sets"][1]["release"] == 1
        assert get("/sets/imports/data/qpdac.json") == get("/1/data/qpdac.json")
        assert get("/3/sets/imports/data/qpdac.json") == get("/3/data/qpdac.json")
        assert get("/3/sets/qpda/data/qpdac.json") == get("/2/data/qpdac.json")
        report = "sets/imports/docs/reviews/beta/run/model/report/"
        assert b"&lt;/script&gt; 16" in get("/" + report)
        assert b"&lt;/script&gt; 10" in get("/3/" + report)
        assert b'href="/3/#/overview?set=imports"' in get("/3/sets/imports/reports/")


def test_shared_tools_use_the_download_name_to_identify_the_set(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    named = _archive(tmp_path / "stats-statistics-release-1-date.zip", 10, "shared")
    unknown = _archive(tmp_path / "unknown.zip", 10, "shared")
    with _server(monkeypatch, named, unknown) as port:
        assert json.loads(_get(port, "/" + CATALOG))["default"] == "stats"
        assert b"unknown.zip" in _get(port, "/releases/")


def test_original_format_alone_keeps_its_viewer(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    with _server(monkeypatch, _archive(tmp_path / "original.zip", 1)) as port:
        assert b"original.zip" in _get(port, "/")
        assert b"qpdac-9UexGa6z.js" in _get(port, "/1/")


def test_invalid_archives_fail_before_starting_a_server(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    with pytest.raises(QpdaError, match="at least one"):
        serve_archives(())
    with pytest.raises(QpdaError, match="not a readable"):
        serve_archives((tmp_path / "missing.zip",))
    archive = _archive(tmp_path / "future.zip", 999)
    with pytest.raises(QpdaError, match="Unsupported QPDAC export format 999"):
        serve_archives((archive,))
    with pytest.raises(QpdaError, match="Invalid comparison ID"):
        serve_archives((_archive(tmp_path / "bad.zip", 11, imported="current"),))
    monkeypatch.setattr(portable, "_MAX_FILE", 10)
    with pytest.raises(QpdaError, match="too large"):
        serve_archives((archive,))
