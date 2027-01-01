import unittest
from unittest.mock import patch
from web_quality.publication import sitemap_report, publication_report, validate_expected
from web_quality.url_audit import inspect_sitemap, verify_publication

NS = "http://www.sitemaps.org/schemas/sitemap/0.9"

def xml(entries, root="urlset"):
    child = "url" if root == "urlset" else "sitemap"
    return (f'<{root} xmlns="{NS}">' + "".join(f"<{child}><loc>{loc}</loc></{child}>" for loc in entries) + f"</{root}>").encode()

class SitemapTests(unittest.TestCase):
    def test_valid(self):
        r = sitemap_report(xml(["https://example.com/a", "https://example.com/b"]))
        self.assertEqual((r["status"], r["entry_count"]), ("pass", 2))

    def test_index(self):
        self.assertEqual(sitemap_report(xml(["https://example.com/sitemap.xml"], "sitemapindex"))["type"], "sitemapindex")

    def test_invalid_and_duplicate(self):
        r = sitemap_report(xml(["https://example.com/a", "https://example.com/a", "/relative"]))
        self.assertEqual((r["status"], r["invalid_location_count"], r["duplicate_location_count"]), ("fail", 1, 1))

    def test_empty(self):
        self.assertEqual(sitemap_report(xml([]))["status"], "fail")

    def test_dtd_rejected(self):
        with self.assertRaises(ValueError):
            sitemap_report(b'<!DOCTYPE urlset [<!ENTITY x "test">]>' + xml([]))

    def test_bad_xml(self):
        for data in (b"<broken", b"<urlset/>", b"x" * 500001):
            with self.subTest(data=data[:20]), self.assertRaises(ValueError):
                sitemap_report(data)

    @patch("web_quality.url_audit._run_worker")
    def test_worker(self, worker):
        inspect_sitemap("https://example.com/sitemap.xml")
        worker.assert_called_once_with("https://example.com/sitemap.xml", mode="sitemap")

class PublicationTests(unittest.TestCase):
    def setUp(self):
        self.audit = {"http_status": 200, "final_url": "https://example.com/", "x_robots_tag": [], "checks": [
            {"code": "title", "actual": ["Example"]},
            {"code": "description", "actual": ["Description"]},
            {"code": "canonical", "actual": ["https://example.com/"]},
            {"code": "html_lang", "actual": "en"},
            {"code": "image_count", "actual": 2},
            {"code": "meta_robots", "actual": ["index, follow"]},
        ]}

    def test_matching(self):
        expected = {"title": "Example", "min_images": 2, "expect_indexable": True, "final_url": "https://example.com/"}
        self.assertEqual(publication_report(self.audit, expected)["status"], "pass")

    def test_mismatch(self):
        self.assertEqual(publication_report(self.audit, {"title": "Wrong"})["status"], "fail")

    def test_header_noindex(self):
        self.audit["x_robots_tag"] = ["googlebot: noindex"]
        self.assertEqual(publication_report(self.audit, {"expect_indexable": True})["status"], "fail")
        self.assertEqual(publication_report(self.audit, {"expect_indexable": False})["status"], "pass")

    def test_invalid_expectations(self):
        for expected in ({}, {"unknown": True}, {"min_images": -1}, {"expect_indexable": "true"}, {"title": ""}):
            with self.subTest(expected=expected), self.assertRaises(ValueError):
                validate_expected(expected)

    def test_not_audited(self):
        self.assertEqual(publication_report({"http_status": 404}, {"title": "Example"})["status"], "not_audited")

    @patch("web_quality.url_audit.inspect_url")
    def test_network_wrapper(self, fetch):
        fetch.return_value = self.audit
        self.assertEqual(verify_publication("https://example.com/", {"title": "Example"})["status"], "pass")
        fetch.assert_called_once_with("https://example.com/", True, 0)
