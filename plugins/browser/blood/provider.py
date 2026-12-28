"""Blood Browser as a Hermes browser backend: a local headless browser, started on demand.

`browser.cloud_provider: blood` makes browser_exec drive Blood over CDP. Each browser session
starts its own `blood-browser serve --cdp` on a free loopback port and stops it on close.
On Windows the CDP server only exists in the Linux build, so Blood runs inside WSL2
(WSL forwards localhost ports to Windows). If Blood fails to start, Hermes falls back to
its local Chromium on its own; private/LAN URLs also go to local Chromium (hybrid routing).
"""
from __future__ import annotations

import logging
import os
import shutil
import socket
import subprocess
import threading
import time
import urllib.request
from pathlib import Path
from typing import Optional

from agent.browser_provider import BrowserProvider

logger = logging.getLogger(__name__)

READY_TIMEOUT_S = 25  # a cold WSL start can take several seconds
IS_WINDOWS = os.name == "nt"
# Path inside WSL (Windows) or on the host (Linux/macOS). Override with BLOOD_BROWSER_BIN.
DEFAULT_BIN = "~/.local/bin/blood-browser"

_servers: dict[str, subprocess.Popen] = {}
_lock = threading.Lock()


def host_binary() -> Optional[str]:
    """Linux/macOS: the blood-browser executable, or None."""
    explicit = os.environ.get("BLOOD_BROWSER_BIN")
    if explicit:  # an explicit choice wins, even when wrong: never silently run another binary
        path = Path(explicit).expanduser()
        return str(path) if path.is_file() else None
    for candidate in (shutil.which("blood-browser"), str(Path(DEFAULT_BIN).expanduser())):
        if candidate and Path(candidate).expanduser().is_file():
            return str(Path(candidate).expanduser())
    return None


def serve_cmd(port: int) -> str:
    """Server command line; stop_server matches it too, so start and stop can't drift apart."""
    # --shared: Blood isolates each CDP client by default, so the vault supervisor (a second client)
    # only saw its own about:blank and browser_vault failed with "Open the site's login page first".
    # One browser per session: harness, supervisor and vault attach to the same pages.
    return f"serve --cdp --shared --port={port}"


def serve_argv(port: int) -> list[str]:
    serve = serve_cmd(port)
    if IS_WINDOWS:
        wsl_bin = os.environ.get("BLOOD_BROWSER_BIN", DEFAULT_BIN)
        # bash expands "~"; exec replaces bash so the server is the process we stop.
        return ["wsl.exe", "-e", "bash", "-c", f"exec {wsl_bin} {serve}"]
    exe = host_binary()
    if not exe:
        raise RuntimeError("blood-browser not found (set BLOOD_BROWSER_BIN or install it, see README)")
    return [exe, *serve.split()]


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def http(url: str, method: str = "GET", timeout: float = 1.0) -> bytes:
    req = urllib.request.Request(url, method=method)
    with urllib.request.urlopen(req, timeout=timeout) as r:  # loopback only, URL built here
        return r.read()


def stop_server(session_id: str) -> None:
    """Stop one server. Never raises."""
    with _lock:
        proc = _servers.pop(session_id, None)
    port = session_id.rsplit("-", 1)[-1]
    if IS_WINDOWS and port.isdigit():
        # Killing wsl.exe does not always stop the Linux process, so stop it by its exact command line.
        try:
            subprocess.run(["wsl.exe", "-e", "pkill", "-f", f"{serve_cmd(int(port))}$"],
                           capture_output=True, timeout=15)
        except Exception as e:  # health: allow BLE001 -- cleanup must not raise
            logger.debug("blood: pkill in WSL failed for %s: %s", session_id, e)
    if proc is not None:
        try:
            proc.terminate()
            proc.wait(timeout=5)
        except Exception:  # health: allow BLE001 -- cleanup must not raise
            try:
                proc.kill()
            except Exception:
                pass


class BloodBrowserProvider(BrowserProvider):
    @property
    def name(self) -> str:
        return "blood"

    @property
    def display_name(self) -> str:
        return "Blood Browser (local)"

    def get_setup_schema(self) -> dict:
        return {"name": "Blood Browser (local)", "badge": "free",
                "tag": "Local headless browser, no key; on Windows runs in WSL2", "env_vars": []}

    def is_available(self) -> bool:
        # Cheap checks only. A missing binary inside WSL shows up at create_session,
        # and Hermes then falls back to local Chromium.
        return shutil.which("wsl.exe") is not None if IS_WINDOWS else host_binary() is not None

    def create_session(self, task_id: str) -> dict[str, object]:
        port = free_port()
        session_id = f"blood-{port}"
        proc = subprocess.Popen(serve_argv(port), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                stderr=subprocess.PIPE, text=True)
        with _lock:
            _servers[session_id] = proc
        base = f"http://127.0.0.1:{port}"
        deadline = time.monotonic() + READY_TIMEOUT_S
        while time.monotonic() < deadline:
            if proc.poll() is not None:
                err = (proc.stderr.read() if proc.stderr else "").strip()[-300:]
                stop_server(session_id)
                raise RuntimeError(f"blood-browser serve exited with code {proc.returncode}: {err or 'no output'}")
            try:
                http(f"{base}/json/version")
                break
            except OSError:
                time.sleep(0.3)
        else:
            stop_server(session_id)
            raise RuntimeError(f"blood-browser did not answer on {base} within {READY_TIMEOUT_S}s")
        try:
            http(f"{base}/json/new?about:blank", method="PUT", timeout=5)  # Blood starts with no page
        except OSError as e:
            logger.debug("blood: could not pre-open a page: %s", e)
        logger.info("Started Blood Browser %s for %s", session_id, task_id)
        return {"session_name": f"blood-{task_id}", "bb_session_id": session_id,
                "cdp_url": base, "features": {"local": True, "blood": True}}

    def close_session(self, session_id: str) -> bool:
        stop_server(session_id)
        return True

    def emergency_cleanup(self, session_id: str) -> None:
        stop_server(session_id)
