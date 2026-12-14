#!/usr/bin/env python3
"""Build the container's private Pi configuration from the two local endpoint URLs."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import cast
from urllib.parse import urlsplit

MODELS = {
    "qwen": "Qwen/Qwen4-35B-A3B-FP8",
    "deepseek": "DeepSeek-V4-Flash-DSpark",
}
CONTEXT_WINDOW = 1_048_576
MAX_TOKENS = 65_536


def load_endpoints(path: Path) -> dict[str, str]:
    """Accept only the two base URLs. Never echo a private URL on error."""
    try:
        raw: object = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(raw, dict) or raw.keys() != MODELS.keys():
            raise ValueError
        urls: dict[str, str] = {}
        for name, value in cast("dict[str, object]", raw).items():
            if not isinstance(value, str) or any(c.isspace() for c in value):
                raise ValueError
            url = urlsplit(value)
            if (
                url.scheme not in {"http", "https"}
                or not url.hostname
                or url.username is not None
                or url.query
                or url.fragment
                or url.port == 0
            ):
                raise ValueError
            urls[name] = value
    except (OSError, ValueError):
        sys.exit("Invalid endpoints.json. Supply only qwen and deepseek HTTP(S) base URLs.")
    return urls


def configure(agent: Path, urls: dict[str, str]) -> None:
    """Write only inside the container's temporary agent directory."""
    providers = {
        f"local-{name}": {
            "baseUrl": urls[name],
            "api": "openai-completions",
            "apiKey": "unused",
            "models": [{"id": model, "contextWindow": CONTEXT_WINDOW, "maxTokens": MAX_TOKENS}],
        }
        for name, model in MODELS.items()
    }
    agent.mkdir(parents=True, exist_ok=True)
    (agent / "models.json").write_text(json.dumps({"providers": providers}), encoding="utf-8")


def check_image() -> None:
    """Check Pi's loaded models without contacting either server."""
    with tempfile.TemporaryDirectory() as folder:
        agent = Path(folder)
        configure(agent, {name: f"https://{name}.invalid/v1" for name in MODELS})
        # The pinned Pi executable in the image is independent of the mounted checkout.
        command = ["/usr/local/bin/pi", "--agent-dir", str(agent), "--list-models", "local-"]
        output = subprocess.check_output(command, text=True)  # noqa: S603 (fixed image command)
        # Pi prints the context and output sizes in decimal M and K.
        for name, model in MODELS.items():
            expected = [f"local-{name}", model, "1.0M", "65.5K"]
            if not any(line.split()[:4] == expected for line in output.splitlines()):
                sys.exit(f"Pi did not load the expected {name} model and token limits.")
            print(f"{name}: {model}, contextWindow={CONTEXT_WINDOW}, maxTokens={MAX_TOKENS}")


if __name__ == "__main__":
    if sys.argv[1:] == ["--check"]:
        check_image()
    elif not sys.argv[2:]:
        sys.exit("Usage: qpdac-prepare-pi <endpoints.json> <command> [args...]")
    else:
        folder = Path.home() / ".config/qpda/pi-agent"
        configure(folder, load_endpoints(Path(sys.argv[1])))
        os.environ["PI_CODING_AGENT_DIR"] = str(folder)
        print(f"Qwen and DeepSeek: maxTokens={MAX_TOKENS} per reply", file=sys.stderr)
        os.execvp(sys.argv[2], sys.argv[2:])  # noqa: S606 (forward Docker argv without a shell)
