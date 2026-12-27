"""Blood Browser extract provider: local, keyless web_extract via the blood-browser CLI.

One `blood-browser render --outputs markdown` call fetches every URL in parallel and
prints one JSON line per page (`request_id` is the 1-based position in the URL list).
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path
from typing import Any

from agent.web_search_provider import WebSearchProvider
from hermes_constants import get_hermes_home

# Pages render in parallel inside one process; this bounds the whole batch.
BATCH_TIMEOUT_S = 90


def blood_exe() -> str | None:
    """BLOOD_BROWSER_BIN, then $HERMES_HOME/tools/blood-browser/, then PATH, then ~/.local/bin
    (a Hermes service often runs without ~/.local/bin on PATH)."""
    tools = Path(get_hermes_home()) / "tools" / "blood-browser"
    for c in (os.environ.get("BLOOD_BROWSER_BIN"), tools / "blood-browser.exe", tools / "blood-browser",
              shutil.which("blood-browser"), Path("~/.local/bin/blood-browser").expanduser()):
        if c and Path(c).expanduser().is_file():
            return str(Path(c).expanduser())
    return None


def parse_render_output(stdout: str, urls: list[str], fmt: str) -> list[dict[str, Any]]:
    """Map blood-browser JSON lines back onto the requested URLs, in request order."""
    by_id: dict[int, dict] = {}
    for line in stdout.splitlines():
        try:
            row = json.loads(line)
            if "request_id" not in row and fmt in row and len(urls) == 1:
                # With one URL, Blood prints only {"<fmt>": ...}, no request_id or metadata.
                row = {"request_id": 1, "data": row}
            by_id[int(row["request_id"])] = row
        except (ValueError, KeyError, TypeError):
            continue  # stray non-JSON line; the URL it belonged to reports "no output" below
    results = []
    for i, url in enumerate(urls, start=1):
        row = by_id.get(i)
        if row is None:
            results.append({"url": url, "title": "", "content": "", "raw_content": "",
                            "error": "Blood Browser returned no output for this URL"})
            continue
        if "error" in row:
            err = row["error"]
            msg = f"{err.get('code', 'error')}: {err.get('message', '')}" if isinstance(err, dict) else str(err)
            results.append({"url": url, "title": "", "content": "", "raw_content": "", "error": msg})
            continue
        content = (row.get("data") or {}).get(fmt, "") or ""
        entry = {"url": row.get("url") or url, "title": row.get("title", "") or "",
                 "content": content, "raw_content": content,
                 "metadata": {"sourceURL": url, "statusCode": row.get("status")}}
        status = row.get("status") or 0
        if not content:
            entry["error"] = f"HTTP {status}, empty page" if status >= 400 else "Empty page"
        results.append(entry)
    return results


class BloodWebSearchProvider(WebSearchProvider):
    """Extract-only provider. Search stays on the configured search backend."""

    @property
    def name(self) -> str:
        return "blood"

    @property
    def display_name(self) -> str:
        return "Blood Browser (local)"

    def is_available(self) -> bool:
        return blood_exe() is not None

    def supports_search(self) -> bool:
        return False

    def supports_extract(self) -> bool:
        return True

    def extract(self, urls: list[str], **kwargs: Any) -> list[dict[str, Any]]:
        fmt = "html" if kwargs.get("format") == "html" else "markdown"
        exe = blood_exe()
        if not exe:
            return [{"url": u, "title": "", "content": "", "raw_content": "",
                     "error": "blood-browser not found (set BLOOD_BROWSER_BIN or install it, see README)"} for u in urls]
        try:
            proc = subprocess.run([exe, "render", *urls, "--outputs", fmt],
                                  capture_output=True, text=True, encoding="utf-8",
                                  errors="replace", timeout=BATCH_TIMEOUT_S)
        except subprocess.TimeoutExpired:
            return [{"url": u, "title": "", "content": "", "raw_content": "",
                     "error": f"Blood Browser timed out after {BATCH_TIMEOUT_S}s"} for u in urls]
        # Non-zero exit just means at least one page failed; per-page errors are in stdout.
        return parse_render_output(proc.stdout, urls, fmt)
