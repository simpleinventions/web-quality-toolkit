"""Remote MCP transport for deterministic HTML audits."""
import os
from importlib.metadata import version
from mcp.server.fastmcp import FastMCP
from starlette.responses import JSONResponse
from . import audit_html
from .extended import extended_report, compare_pages as compare_html

mcp = FastMCP(
    "Simple Inventions Web Quality",
    host=os.environ.get("MCP_HOST", "127.0.0.1"),
    port=int(os.environ.get("MCP_PORT", "18101")),
    stateless_http=True,
    json_response=True,
)

@mcp.tool()
def ping() -> str:
    """Check MCP server availability."""
    return "Simple Inventions MCP is working"

@mcp.tool()
def inspect_html(html: str, expect_indexable: bool = True, min_images: int = 0) -> dict:
    """Audit supplied HTML metadata, robots directives, headings and image markup. Does not fetch URLs or verify actual indexing."""
    if len(html.encode("utf-8")) > 500_000:
        raise ValueError("HTML exceeds 500 KB")
    return audit_html(html, expect_indexable, min_images)

@mcp.tool()
def inspect_structured_data(html: str) -> dict:
    """Inspect JSON-LD syntax and observed types in supplied HTML."""
    return extended_report(html, "structured_data")

@mcp.tool()
def inspect_hreflang(html: str) -> dict:
    """Inspect alternate language link syntax in supplied HTML."""
    return extended_report(html, "hreflang")

@mcp.tool()
def inspect_social_metadata(html: str) -> dict:
    """Observe Open Graph and Twitter metadata in supplied HTML."""
    return extended_report(html, "social_metadata")

@mcp.tool()
def inspect_accessibility(html: str) -> dict:
    """Observe static accessibility markup hints in supplied HTML."""
    return extended_report(html, "accessibility")

@mcp.tool()
def inspect_content(html: str) -> dict:
    """Observe text estimates and heading structure in supplied HTML."""
    return extended_report(html, "content")

@mcp.tool()
def audit_page(html: str) -> dict:
    """Combine static SEO and extended observations for supplied HTML."""
    return extended_report(html, "page")

@mcp.tool()
def compare_pages(before_html: str, after_html: str) -> dict:
    """Compare two supplied HTML documents for SEO and extended audit changes."""
    return compare_html(before_html, after_html)

# Disabled by default until the operator validates network safety.
if os.environ.get("MCP_ENABLE_URL_AUDIT") == "1":
    from .url_audit import (inspect_url as audit_url, inspect_http_headers as audit_headers,
                            inspect_robots as audit_robots, inspect_ai_accessibility as audit_ai,
                            inspect_sitemap as audit_sitemap, verify_publication as audit_publication, inspect_llms_txt as audit_llms)

    @mcp.tool()
    def inspect_url(url: str, expect_indexable: bool = True, min_images: int = 0) -> dict:
        """Fetch and audit a public HTTPS HTML page. Up to three validated redirects; no private addresses."""
        return audit_url(url, expect_indexable, min_images)

    @mcp.tool()
    def inspect_http_headers(url: str) -> dict:
        """Observe selected HTTP response headers for a public HTTPS URL."""
        return audit_headers(url)

    @mcp.tool()
    def inspect_robots(url: str) -> dict:
        """Evaluate robots.txt policy for the requested URL path for search crawler tokens."""
        return audit_robots(url)

    @mcp.tool()
    def inspect_ai_accessibility(url: str) -> dict:
        """Evaluate robots.txt policy for selected AI crawler tokens. Does not verify actual crawler access."""
        return audit_ai(url)

    @mcp.tool()
    def inspect_sitemap(url: str) -> dict:
        """Inspect one uncompressed XML sitemap at its HTTPS URL. Does not crawl listed URLs."""
        return audit_sitemap(url)

    @mcp.tool()
    def verify_publication(url: str, expected: dict) -> dict:
        """Compare fetched HTML with expected title, description, canonical, html_lang, final_url, min_images or expect_indexable."""
        return audit_publication(url, expected)

    @mcp.tool()
    def inspect_llms_txt(url: str) -> dict:
        """Observe informal llms.txt format hints at the origin root."""
        return audit_llms(url)

@mcp.custom_route("/health", methods=["GET"])
async def health(request):
    return JSONResponse({
        "status": "ok",
        "service": "si-web-quality-mcp",
        "version": version("si-web-quality-toolkit"),
    })

def main():
    mcp.run(transport="streamable-http")

if __name__ == "__main__":
    main()
