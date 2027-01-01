from mcp.server.fastmcp import FastMCP
from . import audit_html
mcp=FastMCP('Simple Inventions Web Quality')
@mcp.tool()
def inspect_html(html: str, expect_indexable: bool=True, min_images: int=0) -> dict:
    """Check supplied HTML metadata, robots directives and image markup. Does not fetch URLs."""
    return audit_html(html,expect_indexable,min_images)
def main():
    mcp.run(transport='stdio')
if __name__=='__main__': main()
