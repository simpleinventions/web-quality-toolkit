import unittest
import subprocess
from unittest.mock import patch
from web_quality.url_audit import parse_url, public_ipv4, inspect_url, _inspect_url

class URLTests(unittest.TestCase):
    def test_valid(self):
        self.assertEqual(parse_url("https://example.com/a?q=1"), ("example.com", "/a?q=1"))

    def test_bad_urls(self):
        for url in ("http://example.com", "https://127.0.0.1", "https://[::1]", "https://example.com:8443", "https://user@example.com", "https://localhost", "https://2130706433", "https://example.com/\n"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                parse_url(url)

    @patch("web_quality.url_audit.socket.getaddrinfo")
    def test_private_dns(self, dns):
        for ip in ("127.0.0.1", "10.0.0.1", "169.254.169.254", "192.168.1.1", "100.64.0.1", "224.0.0.1"):
            dns.return_value = [(2, 1, 6, "", (ip, 443))]
            with self.subTest(ip=ip), self.assertRaises(ValueError):
                public_ipv4("example.com")

    @patch("web_quality.url_audit.socket.getaddrinfo")
    def test_mixed_dns(self, dns):
        dns.return_value = [(2, 1, 6, "", (ip, 443)) for ip in ("8.8.8.8", "127.0.0.1")]
        with self.assertRaises(ValueError):
            public_ipv4("example.com")

    @patch("web_quality.url_audit.PinnedHTTPS")
    @patch("web_quality.url_audit.public_ipv4", return_value="8.8.8.8")
    def test_redirect_without_location(self, dns, connection):
        connection.return_value.getresponse.return_value.status = 302
        connection.return_value.getresponse.return_value.getheader.return_value = None
        result = _inspect_url("https://example.com")
        self.assertEqual(result["status"], "not_audited")
        connection.return_value.request.assert_called_once()
        connection.return_value.close.assert_called_once()

    @patch("web_quality.url_audit.PinnedHTTPS")
    @patch("web_quality.url_audit.public_ipv4", return_value="8.8.8.8")
    def test_redirect_to_private_literal(self, dns, connection):
        response = connection.return_value.getresponse.return_value
        response.status = 302
        response.getheader.return_value = "https://127.0.0.1/"
        with self.assertRaises(ValueError):
            _inspect_url("https://example.com")
        connection.assert_called_once()

    @patch("web_quality.url_audit.PinnedHTTPS")
    @patch("web_quality.url_audit.public_ipv4", return_value="8.8.8.8")
    def test_redirect_limit(self, dns, connection):
        response = connection.return_value.getresponse.return_value
        response.status = 301
        response.getheader.return_value = "/next"
        result = _inspect_url("https://example.com")
        self.assertEqual(result["redirect_count"], 3)
        self.assertEqual(connection.call_count, 4)

    @patch.dict("os.environ", {"MCP_DENY_IPS": "8.8.8.8"})
    @patch("web_quality.url_audit.socket.getaddrinfo")
    def test_operator_denylist(self, dns):
        dns.return_value = [(2, 1, 6, "", ("8.8.8.8", 443))]
        with self.assertRaises(ValueError):
            public_ipv4("example.com")

    @patch("web_quality.url_audit.subprocess.run")
    def test_worker_deadline(self, run):
        run.side_effect = subprocess.TimeoutExpired("worker", 12)
        with self.assertRaises(TimeoutError):
            inspect_url("https://example.com")
        self.assertEqual(run.call_args.kwargs["timeout"], 12)

if __name__ == "__main__":
    unittest.main()
