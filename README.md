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

Configure a local stdio MCP client with command `web-quality-mcp` (or its absolute path). Tool `inspect_html` accepts HTML text, `expect_indexable` and `min_images`. No network requests or persistent storage. The optional MCP integration requires a client integration test before release.

## Limits and roadmap

This is a static HTML preflight, not a crawler, a complete accessibility audit, or proof of indexing. It does not evaluate HTTP headers, robots.txt, rendered content, image bytes, URLs or actual crawler access. Future releases may add separately secured network and browser checks, hreflang, and expected-versus-actual publication validation.

Contributions and reproducible bug reports are welcome. Do not include private HTML or credentials in issues.
