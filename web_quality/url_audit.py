"""Bounded public HTTPS fetcher. Limited redirects; no proxies or private addresses."""
import http.client
import ipaddress
import os
import re
import socket
import ssl
import threading
import subprocess
import sys
import json
import time
from urllib.parse import urlsplit, urljoin
from . import audit_html
from .robots import robots_report, AI_AGENTS
from .publication import sitemap_report, publication_report, validate_expected
from .extended import llms_report

MAX_BYTES = 500_000
_slots = threading.BoundedSemaphore(2)

def public_ipv4(host):
    addresses = {item[4][0] for item in socket.getaddrinfo(host, 443, socket.AF_INET, socket.SOCK_STREAM)}
    if not addresses or any(not ipaddress.ip_address(a).is_global or ipaddress.ip_address(a).is_multicast for a in addresses):
        raise ValueError("Only public IPv4 destinations are allowed")
    denied = {a.strip() for a in os.environ.get("MCP_DENY_IPS", "").split(",") if a.strip()}
    if addresses & denied:
        raise ValueError("Destination blocked by operator")
    return sorted(addresses)[0]

def parse_url(url):
    if len(url) > 2048 or any(ord(c) <= 32 or ord(c) == 127 for c in url) or "\\" in url:
        raise ValueError("Invalid URL")
    u = urlsplit(url)
    if u.scheme != "https" or not u.hostname or u.username is not None or u.password is not None or u.port not in (None, 443):
        raise ValueError("Only HTTPS on port 443 without credentials is allowed")
    host = u.hostname.encode("idna").decode("ascii").lower().rstrip(".")
    if len(host) > 253 or not re.fullmatch(r"[a-z0-9.-]+", host) or "." not in host:
        raise ValueError("A public hostname is required")
    # Reject numeric hosts and ambiguous numeric forms.
    if not any(c.isalpha() for c in host.rsplit(".", 1)[-1]):
        raise ValueError("IP literals are not accepted")
    path = (u.path or "/") + ("?" + u.query if u.query else "")
    if not path.isascii():
        raise ValueError("Percent-encode non-ASCII URL paths")
    return host, path

class PinnedHTTPS(http.client.HTTPSConnection):
    def __init__(self, host, ip, timeout):
        super().__init__(host, 443, timeout=timeout, context=ssl.create_default_context())
        self.ip = ip

    def connect(self):
        raw = socket.create_connection((self.ip, 443), self.timeout)
        try:
            self.sock = self._context.wrap_socket(raw, server_hostname=self.host)
        except BaseException:
            raw.close()
            raise

def _inspect_url(url, expect_indexable=True, min_images=0, mode='html'):
    """Fetch public HTTPS HTML with at most three validated redirects."""
    host, page_path = parse_url(url)
    if mode in ("robots", "ai", "llms"):
        url = "https://" + host + ("/llms.txt" if mode == "llms" else "/robots.txt")
    if not _slots.acquire(blocking=False):
        raise ValueError("URL inspection busy; retry later")
    conn = None
    try:
        deadline = time.monotonic() + 10
        redirects = []
        current = url
        for hop in range(4):
            if time.monotonic() >= deadline:
                raise TimeoutError("Fetch time budget exceeded")
            host, path = parse_url(current)
            ip = public_ipv4(host)
            conn = PinnedHTTPS(host, ip, 3)
            conn.request("GET", path, headers={"User-Agent": "SI-Web-Quality/0.1", "Accept": {"sitemap": "application/xml, text/xml", "robots": "text/plain", "ai": "text/plain", "llms": "text/plain, text/markdown"}.get(mode, "text/html"), "Accept-Encoding": "identity", "Connection": "close"})
            response = conn.getresponse()
            if response.status not in (301, 302, 303, 307, 308):
                break
            location = response.getheader("Location")
            if not location or hop == 3:
                return {"status": "not_audited", "http_status": response.status, "reason": "Missing redirect location or redirect limit reached", "redirect_count": len(redirects)}
            # Reject control characters before urljoin can normalize them.
            if any(ord(c) <= 32 or ord(c) == 127 for c in location):
                raise ValueError("Invalid redirect location")
            target = urljoin(current, location)
            parse_url(target)
            redirects.append(response.status)
            conn.close()
            conn = None
            current = target
        if mode == "headers":
            names = ("Content-Type", "Content-Length", "Content-Encoding", "X-Robots-Tag", "Cache-Control", "Strict-Transport-Security", "Content-Security-Policy", "X-Content-Type-Options", "Referrer-Policy", "Link", "Vary")
            return {"status": "observed", "http_status": response.status, "final_url": current, "redirect_count": len(redirects), "headers": {name.lower(): response.headers.get_all(name, []) for name in names}, "scope": "Selected response headers from a generic HTTPS GET; not a full security or indexing audit"}
        if mode in ("robots", "ai") and response.status != 200:
            return {"status": "unknown", "http_status": response.status, "final_url": current, "reason": "No successful robots.txt response; crawler-specific error handling varies"}
        if response.status != 200:
            return {"status": "not_audited", "http_status": response.status, "reason": "Only HTTP 200 is audited", "redirect_count": len(redirects)}
        allowed_types = {"robots": ("text/plain",), "ai": ("text/plain",), "llms": ("text/plain", "text/markdown"), "sitemap": ("application/xml", "text/xml", "application/octet-stream")}.get(mode, ("text/html", "application/xhtml+xml"))
        if response.headers.get_content_type() not in allowed_types:
            raise ValueError("Unexpected response content type")
        if response.getheader("Content-Encoding", "identity").lower() != "identity":
            raise ValueError("Compressed responses are not accepted")
        length = response.getheader("Content-Length")
        if length is not None and (not length.isdecimal() or int(length) > MAX_BYTES):
            raise ValueError("Response exceeds size limit or has invalid length")
        data = bytearray()
        while True:
            if time.monotonic() > deadline:
                raise TimeoutError("Fetch time budget exceeded")
            chunk = response.read1(min(8192, MAX_BYTES + 1 - len(data)))
            if not chunk:
                break
            data.extend(chunk)
            if len(data) > MAX_BYTES:
                raise ValueError("Response exceeds 500 KB")
        if mode == "llms":
            report = llms_report(data.decode("utf-8", errors="strict"))
            report.update(http_status=response.status, final_url=current, redirect_count=len(redirects))
            return report
        if mode == "sitemap":
            report = sitemap_report(data)
            report.update(http_status=response.status, final_url=current, redirect_count=len(redirects))
            return report
        if mode in ("robots", "ai"):
            report = robots_report(data.decode("utf-8", errors="strict"), page_path, AI_AGENTS if mode == "ai" else ("Googlebot", "bingbot", "*"))
            report.update(http_status=response.status, final_url=current, redirect_count=len(redirects))
            return report
        charset = response.headers.get_content_charset() or "utf-8"
        if charset.lower() not in ("utf-8", "utf8", "ascii", "us-ascii", "iso-8859-1", "windows-1252"):
            raise ValueError("Unsupported HTML charset")
        audit = audit_html(data.decode(charset, errors="replace"), expect_indexable, min_images)
        audit["http_status"] = response.status
        audit["redirect_count"] = len(redirects)
        audit["final_url"] = current
        audit["x_robots_tag"] = response.headers.get_all("X-Robots-Tag", [])
        audit["scope"] += "; fetched HTTPS HTML; X-Robots-Tag reported but not evaluated"
        return audit
    finally:
        if conn is not None:
            conn.close()
        _slots.release()

# The public wrapper uses a child process so DNS resolution and slow HTTP
# headers cannot hold a server thread indefinitely.
_worker_slots = threading.BoundedSemaphore(2)

def _run_worker(url, expect_indexable=True, min_images=0, mode='html'):
    parse_url(url)
    if type(min_images) is not int or min_images < 0:
        raise ValueError("min_images must be a nonnegative integer")
    if not _worker_slots.acquire(blocking=False):
        raise ValueError("URL inspection busy; retry later")
    try:
        try:
            result = subprocess.run(
                [sys.executable, "-m", "web_quality.url_audit"],
                input=json.dumps([url, expect_indexable, min_images, mode]),
                text=True, capture_output=True, timeout=12,
                check=False,
            )
        except subprocess.TimeoutExpired:
            raise TimeoutError("URL inspection exceeded 12 seconds") from None
        if result.returncode:
            raise ValueError("URL inspection worker failed")
        payload = json.loads(result.stdout)
        if "error" in payload:
            raise ValueError(payload["error"])
        return payload["result"]
    finally:
        _worker_slots.release()

def inspect_url(url, expect_indexable=True, min_images=0):
    return _run_worker(url, expect_indexable, min_images)

def inspect_http_headers(url):
    return _run_worker(url, mode="headers")

def inspect_robots(url):
    return _run_worker(url, mode="robots")

def inspect_ai_accessibility(url):
    return _run_worker(url, mode="ai")

def inspect_llms_txt(url):
    return _run_worker(url, mode="llms")

def inspect_sitemap(url):
    return _run_worker(url, mode="sitemap")

def verify_publication(url, expected):
    validate_expected(expected)
    audit = inspect_url(url, expected.get("expect_indexable", True), expected.get("min_images", 0))
    return publication_report(audit, expected)

if __name__ == "__main__":
    try:
        args = json.load(sys.stdin)
        print(json.dumps({"result": _inspect_url(*args)}))
    except (ValueError, OSError, http.client.HTTPException):
        # Do not expose network exception details from the public endpoint.
        print(json.dumps({"error": "URL blocked, unavailable, or outside audit limits"}))
