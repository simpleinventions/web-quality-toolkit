import unittest
from web_quality import audit_html
GOOD='''<html lang="en"><head><title>Example</title><meta name="description" content="Example page"><link rel="canonical" href="https://example.com/"></head><body><h1>Example</h1><img src="a.png" alt=""></body></html>'''
class AuditTests(unittest.TestCase):
    def test_good(self): self.assertEqual(audit_html(GOOD,min_images=1)['status'],'pass')
    def test_missing_alt(self): self.assertEqual(audit_html(GOOD.replace(' alt=""',''))['status'],'fail')
    def test_noindex(self): self.assertEqual(audit_html(GOOD.replace('</head>','<meta name="robots" content="noindex, follow"></head>'))['status'],'fail')
    def test_allow_noindex(self): self.assertEqual(audit_html(GOOD.replace('</head>','<meta name="robots" content="none"></head>'),False)['status'],'pass')
    def test_image_count(self): self.assertEqual(audit_html(GOOD,min_images=2)['status'],'fail')
    def test_missing_title(self): self.assertEqual(audit_html(GOOD.replace('<title>Example</title>',''))['status'],'fail')
    def test_canonical_warning(self): self.assertEqual(audit_html(GOOD.replace('https://example.com/','/'))['status'],'pass_with_warnings')
    def test_negative(self):
        with self.assertRaises(ValueError): audit_html(GOOD,min_images=-1)
    def test_limit(self):
        with self.assertRaises(ValueError): audit_html('x'*2_000_001)
if __name__=='__main__': unittest.main()
