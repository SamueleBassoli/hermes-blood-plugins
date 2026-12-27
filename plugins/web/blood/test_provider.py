"""Self-check for parse_render_output. Run: python test_provider.py (from the Hermes venv)."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from provider import parse_render_output  # noqa: E402

lines = "\n".join([
    json.dumps({"url": "https://a.test/", "status": 200, "title": "A", "data": {"markdown": "hello"}, "request_id": "1"}),
    json.dumps({"error": {"code": "dns_failed", "message": "no address"}, "request_id": "2"}),
    "not json",
    json.dumps({"url": "https://c.test/", "status": 404, "title": "", "data": {"markdown": ""}, "request_id": "3"}),
])
urls = ["a.test", "b.test", "c.test", "d.test"]
r = parse_render_output(lines, urls, "markdown")
assert [x["url"] for x in r] == ["https://a.test/", "b.test", "https://c.test/", "d.test"], r
assert r[0]["content"] == "hello" and "error" not in r[0] and r[0]["metadata"]["sourceURL"] == "a.test"
assert r[1]["error"] == "dns_failed: no address"
assert r[2]["error"] == "HTTP 404, empty page"
assert "no output" in r[3]["error"]
# Single URL: Blood prints only {"markdown": ...}.
one = parse_render_output(json.dumps({"markdown": "solo"}), ["e.test"], "markdown")
assert one[0]["content"] == "solo" and "error" not in one[0], one
print("ok")
