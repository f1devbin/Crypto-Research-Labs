"""http.get SSRF guards: http(s) only, capped redirects re-checked, provider-cursor host allowlist."""
import http.server
import threading

from crl.data import sources
from crl.data.http import get


def test_refuses_non_http_scheme():
    r = get("file:///etc/passwd")
    assert r.status == 0 and r.body == b""


def test_refuses_redirect_off_http():
    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(302)
            self.send_header("Location", "file:///etc/passwd")
            self.end_headers()

        def log_message(self, *a):
            pass

    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    try:
        r = get(f"http://127.0.0.1:{httpd.server_port}/")
        assert r.status == 0 and r.body == b""
    finally:
        httpd.shutdown()


def test_follows_safe_redirect():
    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path == "/go":
                self.send_response(302)
                self.send_header("Location", "/final")
                self.end_headers()
            else:
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b"ok")

        def log_message(self, *a):
            pass

    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    try:
        r = get(f"http://127.0.0.1:{httpd.server_port}/go")
        assert r.status == 200 and r.body == b"ok"
    finally:
        httpd.shutdown()


def test_next_page_url_stays_on_coinmetrics_host():
    ok = "https://community-api.coinmetrics.io/v4/timeseries/asset-metrics?page=2"
    assert sources._safe_next(ok) == ok
    assert sources._safe_next("https://evil.example/x") is None
    assert sources._safe_next("http://community-api.coinmetrics.io/x") is None
    assert sources._safe_next("file:///etc/passwd") is None
