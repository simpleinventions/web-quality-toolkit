import unittest
from unittest.mock import patch
from web_quality.robots import parse_robots, evaluate, robots_report
from web_quality.url_audit import inspect_http_headers, inspect_robots, inspect_ai_accessibility

class RobotsTests(unittest.TestCase):
    def decision(self, text, agent, path):
        return evaluate(parse_robots(text)[0], agent, path)["decision"]

    def test_specific_group(self):
        text = "User-agent: *\nDisallow: /\nUser-agent: GPTBot\nAllow: /"
        self.assertEqual(self.decision(text, "GPTBot", "/"), "allowed")
        self.assertEqual(self.decision(text, "ClaudeBot", "/"), "disallowed")

    def test_longest_and_tie(self):
        text = "User-agent: *\nDisallow: /private\nAllow: /private/public\nDisallow: /private/public"
        self.assertEqual(self.decision(text, "GPTBot", "/private/public"), "allowed")
        self.assertEqual(self.decision(text, "GPTBot", "/private/x"), "disallowed")

    def test_wildcard_anchor(self):
        text = "User-agent: *\nDisallow: /*.pdf$"
        self.assertEqual(self.decision(text, "GPTBot", "/a.pdf"), "disallowed")
        self.assertEqual(self.decision(text, "GPTBot", "/a.pdf?q=1"), "allowed")

    def test_repeated_groups(self):
        text = "User-agent: GPTBot\nDisallow: /a\nUser-agent: GPTBot\nDisallow: /b"
        self.assertEqual(self.decision(text, "gptbot", "/b"), "disallowed")

    def test_empty_and_encoded_rules(self):
        text = "User-agent: *\nDisallow:\nDisallow: /%61"
        self.assertEqual(self.decision(text, "GPTBot", "/a"), "disallowed")
        self.assertEqual(self.decision(text, "GPTBot", "/b"), "allowed")

    def test_sitemap(self):
        report = robots_report("Sitemap: https://example.com/sitemap.xml", "/", ["GPTBot"])
        self.assertEqual(report["sitemaps"], ["https://example.com/sitemap.xml"])

    @patch("web_quality.url_audit._run_worker")
    def test_shared_worker(self, worker):
        for fn, mode in [(inspect_http_headers, "headers"), (inspect_robots, "robots"), (inspect_ai_accessibility, "ai")]:
            fn("https://example.com/")
            worker.assert_called_with("https://example.com/", mode=mode)
