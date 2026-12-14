"""Exercise the checkout launcher and the installed entry point with a fake Docker CLI."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

from qpda_partlist_review.dock import main
from support import make_executable

BIN = Path(__file__).resolve().parents[1] / "bin"
PREPARE_PI = BIN.parent / "docker/prepare_pi.py"


@pytest.fixture
def checkout(repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    target = (repo / "reviews").rename(tmp_path / "round with spaces")
    (repo / "reviews").symlink_to(target)
    monkeypatch.chdir(repo / "config")
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("PATH", f"{tmp_path}:{BIN}:/usr/bin:/bin")
    for key in ("IMAGE", "HARNESSES", "QPDAC_ENDPOINTS", "QPDAC_HOME"):
        monkeypatch.delenv(key, raising=False)
    make_executable(
        tmp_path,
        "docker",
        """if [ "$1" = context ]; then
    echo "${TEST_ENDPOINT-unix:///tmp/local/docker.sock}"
    exit "${TEST_CONTEXT_STATUS-0}"
fi
printf '%s\\n' "$@" > "$HOME/arguments"
exit "${TEST_RUN_STATUS-17}"
""",
    )
    (tmp_path / "endpoints.json").write_text('{"private":"do-not-print"}', encoding="utf-8")
    return repo


@pytest.fixture
def setup_checkout(checkout: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.chdir(checkout)
    monkeypatch.setenv("PATH", f"{tmp_path}:/usr/bin:/bin")
    monkeypatch.setenv("TEST_RUN_STATUS", "0")
    monkeypatch.delenv("QPDA_SITE_DIR", raising=False)
    for name in ("bin", "Makefile", "setup.sh"):
        (checkout / name).symlink_to(BIN.parent / name)
    return checkout


def test_setup_selects_and_reuses_round_in_a_fresh_shell(
    setup_checkout: Path, tmp_path: Path
) -> None:
    result = subprocess.run(
        [
            "bash",
            "--noprofile",
            "--norc",
            "-ec",
            """source ./setup.sh 2026-12-12-entrypoints
before=$PATH
source ./setup.sh
test "$PATH" = "$before"
test "$QPDA_SITE_DIR" = "$HOME/site"
command -v qpdacdock""",
        ],
        text=True,
        capture_output=True,
        check=True,
    )
    assert "do-not-print" not in result.stdout + result.stderr
    assert result.stdout.splitlines()[-1] == str(setup_checkout / "bin/qpdacdock")
    target = tmp_path / "rounds/2026-12-12-entrypoints/reviews"
    assert (setup_checkout / "reviews").resolve() == target
    assert target.is_dir()
    assert (tmp_path / "round with spaces").is_dir()
    args = (tmp_path / "arguments").read_text().splitlines()
    assert args[-4:] == ["qpdac", "grid", "all", "--dry-run"]
    assert f"{tmp_path}/endpoints.json:/run/qpdac-endpoints.json:ro" in args
    assert args[args.index("--tmpfs") + 1].startswith("/home/qpdac/.config/qpda/pi-agent:")
    assert f"{tmp_path}/home:/home/qpdac" in args
    assert f"{target}:{target}" in args


@pytest.mark.parametrize(
    ("command", "message"),
    [
        ("bash ./setup.sh new", "source ./setup.sh"),
        ("source ./setup.sh ../other", "Usage"),
        ("source ./setup.sh one two", "Usage"),
        ("QPDAC_ENDPOINTS=/missing source ./setup.sh new", "endpoint file"),
    ],
)
def test_setup_errors_leave_round_untouched(
    setup_checkout: Path, tmp_path: Path, command: str, message: str
) -> None:
    result = subprocess.run(["bash", "-c", command], text=True, capture_output=True, check=False)
    assert result.returncode == 2
    assert message in result.stderr
    assert (setup_checkout / "reviews").resolve() == tmp_path / "round with spaces"
    assert not (tmp_path / "arguments").exists()


def test_checkout_launcher_without_python(checkout: Path, tmp_path: Path) -> None:
    (checkout / "uv.lock").touch()
    result = subprocess.run(["qpdacdock", "grid", "all", "--dry-run"], check=False)
    assert result.returncode == 17
    command = (tmp_path / "arguments").read_text().splitlines()
    assert command[:3] == ["run", "--rm", "--init"]
    assert command[command.index("--user") + 1] == f"{os.getuid()}:{os.getgid()}"
    assert command[command.index("--workdir") + 1] == str(checkout)
    assert "HARNESSES=[pi]" in command
    assert f"{checkout}:{checkout}" in command
    target = (checkout / "reviews").resolve()
    assert f"{target}:{target}" in command
    home = tmp_path / ".qpdac-home"
    assert f"{home / 'venv'}:{checkout}/.venv" in command
    assert (home / "venv").is_dir()
    assert command[command.index("qpdac:current") + 1 :] == [
        "qpdac-prepare-pi",
        "/run/qpdac-endpoints.json",
        "uv",
        "run",
        "--frozen",
        "--no-dev",
        "--group",
        "workflow",
        "--group",
        "docs",
        "qpdac",
        "grid",
        "all",
        "--dry-run",
    ]


def test_mount_overrides_and_literal_arguments(
    checkout: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    home, endpoints = tmp_path / "docker home", tmp_path / "private endpoints.json"
    endpoints.write_text("{}", encoding="utf-8")
    monkeypatch.setenv("QPDAC_HOME", str(home))
    monkeypatch.setenv("QPDAC_ENDPOINTS", str(endpoints))
    monkeypatch.setenv("HARNESSES", "all")
    monkeypatch.setenv("IMAGE", "custom")
    monkeypatch.chdir(tmp_path)
    args = ["redact", "--run-dir", "folder with spaces", "--", "-file; $HOME"]
    assert main(["--root", str(checkout), *args]) == 17
    command = (tmp_path / "arguments").read_text().splitlines()
    assert f"{home}:/home/qpdac" in command
    assert f"{endpoints}:/run/qpdac-endpoints.json:ro" in command
    assert "custom:current" in command
    assert "HARNESSES=all" in command
    assert "--frozen" not in command
    assert command[command.index("qpdac") + 1 :] == args


@pytest.mark.parametrize("broken_link", [False, True])
def test_round_required(
    checkout: Path, capfd: pytest.CaptureFixture[str], *, broken_link: bool
) -> None:
    reviews = checkout / "reviews"
    reviews.unlink()
    if broken_link:
        reviews.symlink_to(checkout / "missing")
    assert main(["grid", "all"]) == 2
    assert "make round" in capfd.readouterr().err


def test_update_preview_from_path_without_checkout(
    checkout: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("TEST_CONTEXT_STATUS", "17")
    output = subprocess.run(
        ["qpdacdock", "update", "--dry-run"], capture_output=True, text=True, check=True
    )
    assert output.stdout.strip() == (
        "ghcr.io/wolski/qpda-partlist-review:latest -> local Docker (qpdac:current)"
    )
    assert not (tmp_path / "arguments").exists()


@pytest.mark.parametrize("args", [["update"], ["grid", "all", "--dry-run"]])
@pytest.mark.parametrize("endpoint", ["ssh://remote.invalid", "tcp://remote.invalid:2376", ""])
def test_remote_engine_is_rejected(
    checkout: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capfd: pytest.CaptureFixture[str],
    args: list[str],
    endpoint: str,
) -> None:
    monkeypatch.setenv("TEST_ENDPOINT", endpoint)
    assert main(args) == 2
    assert "local Docker context" in capfd.readouterr().err
    assert not (tmp_path / "arguments").exists()


def test_update_stops_if_context_inspection_fails(
    checkout: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("TEST_CONTEXT_STATUS", "23")
    assert main(["update"]) == 23
    assert not (tmp_path / "arguments").exists()


@pytest.mark.parametrize(
    ("failure", "status"), [("pull", 5), ("inspect", 7), ("run", 9), ("none", 0)]
)
def test_image_tag_changes_only_after_successful_pull_and_smoke_test(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, failure: str, status: int
) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("IMAGE", "custom")
    monkeypatch.setenv("FAIL_AT", failure)
    monkeypatch.setenv("DOCKER_CONTEXT", "desktop-linux")
    monkeypatch.setenv("PATH", f"{tmp_path}{os.pathsep}{os.environ['PATH']}")
    make_executable(
        tmp_path,
        "docker",
        """if [ "$1" = context ]; then
    echo unix:///tmp/local/docker.sock
    exit 0
fi
[ -z "$DOCKER_CONTEXT" ] || exit 97
[ "$DOCKER_HOST" = unix:///tmp/local/docker.sock ] || exit 98
case "$1" in
    pull)
        echo "$2" > pulled
        [ "$FAIL_AT" != pull ] || exit 5
        ;;
    run)
        [ "$FAIL_AT" != run ] || exit 9
        echo "$@" > verified
        ;;
    image)
        if [ "$2" = inspect ] && [ "$5" = "$(cat pulled)" ]; then
            [ "$FAIL_AT" != inspect ] || exit 7
            echo sha256:candidate
        fi
        if [ "$2" = tag ]; then echo "$3 $4" > tagged; fi
        ;;
    *) exit 99 ;;
esac""",
    )
    assert main(["update"]) == status
    assert (tmp_path / "pulled").read_text().strip() == "ghcr.io/wolski/qpda-partlist-review:latest"
    if status:
        assert not (tmp_path / "tagged").exists()
    else:
        verified = (tmp_path / "verified").read_text(encoding="utf-8")
        assert "--pull never --network none sha256:candidate" in verified
        for executable in ("python3", "node", "uv", "pi"):
            assert f"{executable} --version" in verified
        assert "qpdac-prepare-pi --check" in verified
        assert (tmp_path / "tagged").read_text(
            encoding="utf-8"
        ) == "sha256:candidate custom:current\n"


def test_image_settings_match_grid_and_only_take_urls_from_host(tmp_path: Path) -> None:
    urls = {"qwen": "http://qwen.invalid:8000/v1", "deepseek": "https://deepseek.invalid/v1"}
    endpoints = tmp_path / "endpoints.json"
    endpoints.write_text(json.dumps(urls), encoding="utf-8")
    result = subprocess.run(
        [sys.executable, str(PREPARE_PI), str(endpoints), sys.executable, "-c", "print('started')"],
        env={**os.environ, "HOME": str(tmp_path)},
        capture_output=True,
        text=True,
        check=True,
    )
    assert result.stdout.strip() == "started"
    assert "maxTokens=65536" in result.stderr
    assert ".invalid" not in result.stderr
    assert json.loads(endpoints.read_text()) == urls
    settings = tmp_path / ".config/qpda/pi-agent/models.json"
    providers = json.loads(settings.read_text())["providers"]
    grid = yaml.safe_load((BIN.parent / "config/review-grid.yaml").read_text())
    expected = {m["model"] for m in grid["models"] if m["harness"] == "pi"}
    assert {f"{name}/{p['models'][0]['id']}" for name, p in providers.items()} == expected
    for name, url in urls.items():
        provider = providers[f"local-{name}"]
        assert provider["baseUrl"] == url
        assert provider["apiKey"] == "unused"
        assert provider["models"][0]["maxTokens"] == 65_536
        assert provider["models"][0]["contextWindow"] == 1_048_576


@pytest.mark.parametrize(
    "contents",
    [
        "invalid-json",
        '{"qwen":"http://private.invalid/v1"}',
        '{"qwen":null,"deepseek":"http://private.invalid/v1"}',
        '{"qwen":"http://private.invalid/v1","deepseek":"https://name:pass@private.invalid"}',
        '{"qwen":"http://private.invalid","deepseek":"http://private.invalid","maxTokens":16}',
    ],
)
def test_image_rejects_invalid_endpoint_files_without_echoing_them(
    tmp_path: Path, contents: str
) -> None:
    endpoints = tmp_path / "endpoints.json"
    endpoints.write_text(contents, encoding="utf-8")
    result = subprocess.run(
        [sys.executable, str(PREPARE_PI), str(endpoints), sys.executable, "-c", "print('started')"],
        env={**os.environ, "HOME": str(tmp_path)},
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode != 0
    assert "Invalid endpoints.json" in result.stderr
    assert "private.invalid" not in result.stderr
    assert not result.stdout
    assert not (tmp_path / ".config/qpda/pi-agent/models.json").exists()


def test_mounts_the_set_outputs_instead_of_the_legacy_round(checkout: Path, tmp_path: Path) -> None:
    output = tmp_path / "independent rounds"
    output.mkdir()
    (checkout / "output").symlink_to(output)
    assert main(["build-site"]) == 17
    command = (tmp_path / "arguments").read_text().splitlines()
    assert f"{output}:{output}" in command
    old = (checkout / "reviews").resolve()
    assert f"{old}:{old}" not in command
