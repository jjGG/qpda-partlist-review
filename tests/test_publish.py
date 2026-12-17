"""Tests for writing the published site and serving it locally."""

from __future__ import annotations

import queue
import threading
from http.server import ThreadingHTTPServer
from typing import TYPE_CHECKING, override
from urllib.request import urlopen

import pytest
from loguru import logger

from qpda_partlist_review import bundle, publish
from qpda_partlist_review.errors import QpdaError
from qpda_partlist_review.publish import publish_site, serve

if TYPE_CHECKING:
    from pathlib import Path

STARTED: queue.Queue[ThreadingHTTPServer] = queue.Queue()
"""Servers ``OneRequestServer`` has bound, for the test to find their port."""


class OneRequestServer(ThreadingHTTPServer):
    """A server that answers one request and then stops as an interrupt would stop it."""

    timeout = 10

    @override
    def serve_forever(self, poll_interval: float = 0.5) -> None:
        """Announce the bound server, handle one request, then raise ``KeyboardInterrupt``."""
        del poll_interval
        STARTED.put(self)
        self.handle_request()
        raise KeyboardInterrupt


def test_publish_site_needs_the_built_viewer(
    repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(bundle, "WEB_ROOT", tmp_path / "unbuilt")
    with pytest.raises(QpdaError, match=r"^no viewer in .*unbuilt: run make build-web$"):
        publish_site(repo, tmp_path / "site")
    assert not (tmp_path / "site").exists()


def test_serve_needs_a_published_site(tmp_path: Path) -> None:
    with pytest.raises(QpdaError, match=r"^no published site in .*empty: run make docs$"):
        serve(tmp_path / "empty")


def test_serve_answers_with_the_site_files_until_interrupted(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    messages: list[str] = []
    sink = logger.add(messages.append, format="{message}")
    site = tmp_path / "site"
    site.mkdir()
    (site / "index.html").write_text("<p>the comparison</p>", encoding="utf-8")
    monkeypatch.setattr(publish, "ThreadingHTTPServer", OneRequestServer)
    thread = threading.Thread(target=serve, args=(site, "127.0.0.1", 0), daemon=True)
    thread.start()
    port = STARTED.get(timeout=10).server_address[1]
    with urlopen(f"http://127.0.0.1:{port}/index.html", timeout=10) as response:
        assert response.read().decode("utf-8") == "<p>the comparison</p>"
    thread.join(timeout=10)
    assert not thread.is_alive()
    logger.remove(sink)
    assert messages == [f"Serving {site} at http://127.0.0.1:0/\n"]
