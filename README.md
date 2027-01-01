# Web Quality Toolkit

Deterministic HTML checks for developers, editorial teams and AI agents. Built by [Simple Inventions](https://simpleinventions.tech/?utm_source=github&utm_medium=referral&utm_campaign=si_open_source&utm_content=toolkit_readme), an AI automation and software development company in Spain.

## Quick start

Python 3.10+; core has no third-party dependencies. From a checkout:

```sh
python -m pip install .
web-quality example.html --min-images 1
python -m unittest discover -s tests -v
```

Checks title, description, canonical, generic meta robots, document language, H1 count, image count, alt attributes and source attributes. JSON output distinguishes errors from warnings. CLI exits 1 on failed checks, 0 otherwise, 2 on invalid input. Empty alt is allowed for decorative images; its appropriateness is not evaluated.

## MCP (experimental)

```sh
python -m pip install '.[mcp]'
web-quality-mcp
```

Configure a local stdio MCP client with command `web-quality-mcp` (or its absolute path). Tool `inspect_html` accepts HTML text, `expect_indexable` and `min_images`. Local stdio mode performs no network requests and uses no persistent storage.

### Remote HTTP mode (experimental)

Public endpoint: `https://mcp.simpleinventions.tech/seo/mcp` (Streamable HTTP).

| Tool | Purpose |
| --- | --- |
| `ping` | Check availability |
| `inspect_html` | Audit supplied HTML |
| `inspect_url` | Fetch and audit a public HTTPS HTML page |
| `inspect_http_headers` | Observe selected response headers |
| `inspect_robots` | Evaluate robots.txt for Googlebot, bingbot and wildcard policy |
| `inspect_ai_accessibility` | Evaluate robots.txt for selected AI crawler tokens |
| `inspect_sitemap` | Inspect a single uncompressed XML sitemap or sitemap index |
| `verify_publication` | Compare published HTML with expected metadata |

### Extended static tools

| Tool | Arguments |
| --- | --- |
| `inspect_structured_data` | `html` |
| `inspect_hreflang` | `html` |
| `inspect_social_metadata` | `html` |
| `inspect_accessibility` | `html` |
| `inspect_content` | `html` |
| `audit_page` | `html` |
| `compare_pages` | `before_html`, `after_html` |
| `inspect_llms_txt` | `url` |

Static tools accept up to 500 KB of UTF-8 HTML (combined for comparisons). The extended tools report observations, not proof of WCAG compliance, rich result eligibility, ranking, or AI citations. The llms.txt tool fetches the origin root file with the same network restrictions as other remote tools. Linked resources are not fetched.

All network tools accept a `url` parameter. Robots tools evaluate the requested page path against the origin's `/robots.txt`. A non-200 response is reported as unknown, not as permission to crawl. These checks do not establish actual access or AI citations.

Self-hosting: `python -m web_quality.http_server` binds to localhost by default. Network tools are disabled unless `MCP_ENABLE_URL_AUDIT=1`. Set `MCP_DENY_IPS` to operator-owned public IP addresses and configure independent outbound network restrictions before enabling them. Shared limits: public IPv4 HTTPS on port 443, validated redirects (max three), 500 KB body limit, two concurrent workers, 12-second worker timeout. No independent security audit has been completed.

### Publication verification example

```json
{"url":"https://example.com/","expected":{"title":"Example Domain","html_lang":"en","expect_indexable":true}}
```

Supported expected keys: title, description, canonical, html_lang, final_url, min_images, expect_indexable. Supply at least one. String comparisons are exact. Indexability checks are limited to observed generic meta robots and HTTP directives; scoped HTTP noindex directives are conservatively counted as blockers.

For sitemap inspection, supply the sitemap XML URL explicitly. Only a single uncompressed XML document up to 500 KB is inspected. Child sitemaps and listed URLs are not fetched. DTDs and external entities are rejected.

## Limits and roadmap

This is a static HTML preflight, not a crawler, a complete accessibility audit, or proof of indexing. Remote tools additionally observe selected headers and interpret robots.txt rules, but do not evaluate rendered content, image bytes, actual crawler access, or full protocol compliance. Future releases may add recursive sitemap validation, hreflang, richer accessibility and structured-data checks.

Contributions and reproducible bug reports are welcome. Do not include private HTML or credentials in issues.
