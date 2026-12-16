"""The data archive stays separate from the runnable viewer."""

from __future__ import annotations

import json
import queue
import re
import threading
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from typing import TYPE_CHECKING, override
from zipfile import ZipFile

import pytest

from qpda_partlist_review import portable
from qpda_partlist_review.errors import QpdaError
from qpda_partlist_review.portable import release_tools, serve_archives
from qpda_partlist_review.publish import publish_site

if TYPE_CHECKING:
    from pathlib import Path


def _archive(path: Path, version: int) -> Path:
    data = {
        "format": version,
        "title": "Multiple tools",
        "build": {"generated": "2026-12-14T20:39:23Z"},
        "tools": [{"id": "alpha", "title": "Alpha"}, {"id": "beta", "title": "Beta"}],
        "sets": [
            {"id": "qpda", "title": "QPDA", "members": [{"tool": "alpha"}], "is_default": True},
            {"id": "imports", "title": "Import", "members": [{"tool": "beta"}]},
        ],
    }
    with ZipFile(path, "w") as archive:
        archive.writestr("qpdac.json", json.dumps(data))
        archive.writestr("reviews/beta/run/model/report.md", "<script>test</script>")
        archive.writestr("reviews/beta/run/model/prompt.md", "The original prompt")
        archive.writestr("reviews/beta/run/model/session.jsonl", "{}\n")
        archive.writestr("reviews/beta/run/model/adversary/check/adversary.md", "A check")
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
        for version in ("web", "format-1"):
            assert f"qpda_partlist_review/viewer/{version}/index.html" in names
        assert not any(n.endswith(("qpdac.json", ".jsonl", ".zip", ".env")) for n in names)


def test_local_viewer_serves_each_release_and_its_own_evidence(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ready: queue.Queue[ThreadingHTTPServer] = queue.Queue()
    old = _archive(tmp_path / "qpda-release-1-date.zip", 1)
    current = _archive(tmp_path / "current.zip", 10)
    both = _archive(tmp_path / "both.zip", 10)
    with ZipFile(both, "a") as archive:
        archive.writestr("reviews/alpha/run/model/report.md", "Alpha review")

    class TestServer(ThreadingHTTPServer):
        @override
        def serve_forever(self, poll_interval: float = 0.5) -> None:
            ready.put(self)
            super().serve_forever(0.01)
            raise KeyboardInterrupt

    monkeypatch.setattr(portable, "ThreadingHTTPServer", TestServer)
    thread = threading.Thread(target=serve_archives, args=((old, current, both), 0), daemon=True)
    thread.start()
    server = ready.get(timeout=5)

    def get(url: str, status: int = 200) -> bytes:
        connection = HTTPConnection("127.0.0.1", server.server_port, timeout=5)
        try:
            connection.request("GET", url)
            response = connection.getresponse()
            assert response.status == status
            return response.read()
        finally:
            connection.close()

    try:
        assert server.server_address[0] == "127.0.0.1"
        assert b"Release 1" in get("/")
        assert b"Multiple tools" in get("/")
        assert b"qpdac-9UexGa6z.js" in get("/1/")
        assert b"qpdac-9UexGa6z.js" not in get("/2/")
        for index in (1, 2):
            for asset in re.findall(r'\./assets/[^"]+', get(f"/{index}/").decode()):
                assert get(f"/{index}/{asset[2:]}")
        assert json.loads(get("/1/data/qpdac.json"))["format"] == 1
        groups = json.loads(get("/2/data/qpdac.json"))["sets"]
        assert [group["id"] for group in groups] == ["imports"]
        assert groups[0]["is_default"]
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
    finally:
        server.shutdown()
        thread.join(timeout=5)
    assert not thread.is_alive()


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
    monkeypatch.setattr(portable, "_MAX_FILE", 10)
    with pytest.raises(QpdaError, match="too large"):
        serve_archives((archive,))
