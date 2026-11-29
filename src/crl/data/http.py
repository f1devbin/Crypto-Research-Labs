"""Minimal HTTP client with retries (standard library only)."""
import logging
import re
import time
import urllib.error
import urllib.parse
import urllib.request

from crl.config import USER_AGENT

log = logging.getLogger(__name__)

_SCHEME = re.compile(r"^https?://", re.I)
_MAX_REDIRECTS = 5


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Disable urllib's automatic redirects: we follow them manually and re-check the scheme."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


_OPENER = urllib.request.build_opener(_NoRedirect())


class HttpResult:
    def __init__(self, status: int, body: bytes):
        self.status = status
        self.body = body

    @property
    def ok(self) -> bool:
        return self.status == 200 and bool(self.body)


def get(url: str, timeout: int = 60, retries: int = 3, max_bytes: int = 64 * 1024 * 1024) -> HttpResult:
    """GET with retries. http(s) only, at most 5 redirects, each re-checked for scheme.

    404/451/403/429 are returned immediately: retrying does not help.
    """
    current = url
    for _hop in range(_MAX_REDIRECTS + 1):
        if not _SCHEME.match(current):
            log.warning("refusing non-http(s) URL: %s", current)
            return HttpResult(0, b"")
        for attempt in range(1, retries + 1):
            try:
                req = urllib.request.Request(current, headers={"User-Agent": USER_AGENT})
                with _OPENER.open(req, timeout=timeout) as r:
                    body = r.read(max_bytes + 1)
                    if len(body) > max_bytes:
                        log.warning("response exceeds %d bytes for %s", max_bytes, current)
                        return HttpResult(0, b"")
                    return HttpResult(r.status, body)
            except urllib.error.HTTPError as e:
                if e.code in (403, 404, 429, 451):
                    return HttpResult(e.code, b"")
                if e.code in (301, 302, 303, 307, 308) and e.headers.get("Location"):
                    current = urllib.parse.urljoin(current, e.headers["Location"])
                    break  # follow once, then re-validate the scheme at the top of the loop
                log.warning("HTTP %s for %s (attempt %d/%d)", e.code, current, attempt, retries)
            except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
                log.warning("network error for %s: %s (attempt %d/%d)", current, e, attempt, retries)
            time.sleep(2 * attempt)
        else:
            return HttpResult(0, b"")  # retries exhausted on this URL
    return HttpResult(0, b"")  # too many redirects
