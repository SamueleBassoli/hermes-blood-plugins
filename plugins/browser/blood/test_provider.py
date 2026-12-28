"""Small checks for the Blood browser provider. Run: python test_provider.py (with the Hermes venv).
The last check starts a real server, so Blood must be installed (inside WSL on Windows)."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # works whatever the folder is named
import provider as p  # noqa: E402

argv = p.serve_argv(9333)
assert argv[-1].endswith("serve --cdp --shared --port=9333") or argv[-4:] == ["serve", "--cdp", "--shared", "--port=9333"], argv
# stop_server kills the WSL server by this same command line, so it must end the argv.
assert " ".join(argv).endswith(p.serve_cmd(9333)), argv

# A missing binary must raise, so Hermes falls back to local Chromium instead of hanging.
os.environ["BLOOD_BROWSER_BIN"] = "/nonexistent/blood-browser"
try:
    leaked = p.BloodBrowserProvider().create_session("missing")
    p.BloodBrowserProvider().close_session(leaked["bb_session_id"])  # don't leave a server behind
    raise AssertionError("expected RuntimeError")
except (RuntimeError, OSError):
    pass
del os.environ["BLOOD_BROWSER_BIN"]

prov = p.BloodBrowserProvider()
s = prov.create_session("smoke")
assert b"Browser" in p.http(f"{s['cdp_url']}/json/version")
assert prov.close_session(s["bb_session_id"])
print("ok")
