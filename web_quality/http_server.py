"""Remote MCP transport for deterministic HTML audits."""
import os
from importlib.metadata import version
from mcp.server.fastmcp import FastMCP
from starlette.responses import JSONResponse
from . import audit_html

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

# Disabled by default until the operator validates network safety.
if os.environ.get("MCP_ENABLE_URL_AUDIT") == "1":
    from .url_audit import inspect_url as audit_url

    @mcp.tool()
    def inspect_url(url: str, expect_indexable: bool = True, min_images: int = 0) -> dict:
        """Fetch and audit a public HTTPS HTML page. Up to three validated redirects; no private addresses."""
        return audit_url(url, expect_indexable, min_images)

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
