"""Robustness guards from the audit: clean errors instead of crashes, capped I/O."""
import http.server
import threading
import urllib.error

import pytest
import yaml

from crl.data.http import get
from crl.data.ton import raw
from crl.llm import digest as D
from crl.registry import Hypothesis, validate


def test_non_numeric_fee_is_reported_not_a_crash(tmp_path):
    p = tmp_path / "H-999.yaml"
    p.write_text("id: H-999\ntitle: t\nstatus: draft\nfamily: other\ncreated: 2026-01-01\n"
                 "rationale: r\nspec:\n  kind: timing_rule\n  fee: abc\n  universe: [BTCUSDT]\n"
                 "  criterion:\n    min_wins: {}\n  periods: []\n")
    h = Hypothesis(p, yaml.safe_load(p.read_text()) or {})
    errs = validate(h)
    assert any("spec.fee must be a number" in e for e in errs)


def test_raw_rejects_bad_workchain():
    with pytest.raises(ValueError):
        raw("x:abcdef")


def test_http_caps_response_size():
    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.send_header("Content-Length", "1000")
            self.end_headers()
            self.wfile.write(b"x" * 1000)

        def log_message(self, *a):
            pass

    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    try:
        r = get(f"http://127.0.0.1:{httpd.server_port}/", max_bytes=10)
        assert r.status == 0 and r.body == b""
    finally:
        httpd.shutdown()


def test_digest_why_drops_the_body():
    err = urllib.error.HTTPError("http://x", 401, "Unauthorized", {}, None)
    msg = D._why(err)
    assert "401" in msg and "Unauthorized" in msg
    assert "secret" not in msg
