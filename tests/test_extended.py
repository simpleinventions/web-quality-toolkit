import unittest
from unittest.mock import patch
from web_quality.extended import extended_report, compare_pages, llms_report
from web_quality.url_audit import inspect_llms_txt

class ExtendedTests(unittest.TestCase):
    def test_jsonld(self):
        r = extended_report('<script type="application/ld+json">{"@graph":[{"@type":"Article"},{"@type":["Person","Thing"]}]}</script>', "structured_data")
        self.assertEqual(r["types"], ["Article", "Person", "Thing"])
        self.assertEqual(r["invalid_blocks"], 0)

    def test_invalid_jsonld(self):
        for value in ("{", "NaN", "123"):
            r = extended_report(f'<script type="application/ld+json">{value}</script>', "structured_data")
            self.assertEqual(r["status"], "fail")

    def test_hreflang(self):
        html = '<link rel="alternate" hreflang="en" href="https://example.com/en"><link rel="alternate" hreflang="EN" href="/en">'
        r = extended_report(html, "hreflang")
        self.assertEqual(r["invalid_count"], 1)
        self.assertEqual(r["duplicate_language_count"], 1)

    def test_social(self):
        r = extended_report('<meta property="og:title" content="Example">', "social_metadata")
        self.assertEqual(r["tags"]["og:title"], ["Example"])
        self.assertIn("og:image", r["missing_common_og"])

    def test_accessibility(self):
        r = extended_report('<main><img src="a"><img alt=""><label for="x">Name</label><input id="x"><input id="y"></main>', "accessibility")
        self.assertEqual(r["images_without_alt"], 1)
        self.assertEqual(r["controls_without_explicit_label_hint"], 1)

    def test_content(self):
        r = extended_report('<head><title>Ignored</title></head><h1>One</h1><h3>Two words</h3><script>ignored</script>', "content")
        self.assertEqual(r["approximate_word_count"], 3)
        self.assertEqual(r["heading_level_jumps"], 1)

    def test_page(self):
        r = extended_report("<h1>Example</h1>", "page")
        self.assertIn("seo", r)
        self.assertIn("structured_data", r)

    def test_compare(self):
        r = compare_pages("<title>A</title>", "<title>B</title><h1>New</h1>")
        self.assertIn("title", [c["code"] for c in r["seo_changes"]])
        self.assertIn("content", r["changed_sections"])

    def test_limits(self):
        with self.assertRaises(ValueError):
            extended_report("x" * 500001, "page")
        with self.assertRaises(ValueError):
            compare_pages("x" * 300000, "x" * 300000)

    def test_llms(self):
        r = llms_report("# Example\n## Docs\n- [Guide](https://example.com/guide)")
        self.assertEqual((r["h1_count"], r["section_count"], r["markdown_link_count"]), (1, 1, 1))

    @patch("web_quality.url_audit._run_worker")
    def test_llms_worker(self, worker):
        inspect_llms_txt("https://example.com/")
        worker.assert_called_once_with("https://example.com/", mode="llms")
