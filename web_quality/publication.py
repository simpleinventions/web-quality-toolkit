"""Static sitemap and publication checks, without fetching linked resources."""
import re
from collections import Counter
from urllib.parse import urlsplit
from xml.parsers import expat
from . import audit_html

NS = "http://www.sitemaps.org/schemas/sitemap/0.9"

def absolute_url(value):
    try:
        u = urlsplit(value)
        return bool(u.scheme in ("http", "https") and u.hostname and not u.username and not u.password and not u.fragment and not any(c.isspace() for c in value) and len(value) <= 2048)
    except ValueError:
        return False

def sitemap_report(data):
    """Parse a single uncompressed XML sitemap; reject DTDs and entities."""
    if len(data) > 500_000:
        raise ValueError("Sitemap exceeds 500 KB")
    parser = expat.ParserCreate(namespace_separator=" ")
    stack, locations = [], []
    root = None
    entries = 0
    current = None
    capture = False
    buffer = []
    def reject(*args):
        raise ValueError("XML DTDs and external entities are forbidden")
    def start(name, attrs):
        nonlocal root, entries, current, capture, buffer
        stack.append(name)
        if len(stack) > 32:
            raise ValueError("XML nesting limit exceeded")
        if len(stack) == 1:
            root = name
            if root not in (NS + " urlset", NS + " sitemapindex"):
                raise ValueError("Expected sitemap namespace and urlset or sitemapindex")
        entry = NS + (" url" if root.endswith(" urlset") else " sitemap")
        if len(stack) == 2 and name == entry:
            entries += 1
            current = []
        if len(stack) == 3 and current is not None and name == NS + " loc":
            capture, buffer = True, []
        elif capture:
            raise ValueError("Nested markup in loc")
    def chars(value):
        if capture:
            buffer.append(value)
    def end(name):
        nonlocal current, capture
        if capture and len(stack) == 3:
            current.append("".join(buffer).strip())
            capture = False
        if len(stack) == 2 and current is not None:
            locations.append(current[0] if len(current) == 1 else "")
            current = None
        stack.pop()
    parser.StartDoctypeDeclHandler = reject
    parser.EntityDeclHandler = reject
    parser.ExternalEntityRefHandler = reject
    parser.StartElementHandler = start
    parser.EndElementHandler = end
    parser.CharacterDataHandler = chars
    try:
        parser.Parse(bytes(data), True)
    except expat.ExpatError as exc:
        raise ValueError("Malformed sitemap XML") from exc
    valid = [loc for loc in locations if absolute_url(loc)]
    duplicates = [loc for loc, count in Counter(valid).items() if count > 1]
    invalid = entries - len(valid)
    return {
        "status": "fail" if invalid or not entries or duplicates else "pass",
        "type": root.split(" ")[-1], "entry_count": entries,
        "valid_location_count": len(valid), "invalid_location_count": invalid,
        "duplicate_location_count": len(duplicates),
        "sample_locations": valid[:20],
        "scope": "One XML document only; linked URLs and child sitemaps are not fetched. Not full sitemap protocol validation."
    }

EXPECTED_KEYS = {"title", "description", "canonical", "html_lang", "final_url", "min_images", "expect_indexable"}

def validate_expected(expected):
    if not isinstance(expected, dict) or not expected or set(expected) - EXPECTED_KEYS:
        raise ValueError("Supply at least one supported expected field")
    for key, value in expected.items():
        if key == "min_images":
            if type(value) is not int or not 0 <= value <= 100000:
                raise ValueError("Invalid min_images")
        elif key == "expect_indexable":
            if type(value) is not bool:
                raise ValueError("expect_indexable must be boolean")
        elif not isinstance(value, str) or not value.strip() or len(value) > 4096:
            raise ValueError("Expected text must be nonempty and at most 4096 characters")
    return expected

def publication_report(audit, expected):
    validate_expected(expected)
    if audit.get("http_status") != 200 or "checks" not in audit:
        return {"status": "not_audited", "http_status": audit.get("http_status"), "reason": "No successful HTML audit"}
    actual = {c["code"]: c["actual"] for c in audit["checks"]}
    checks = []
    for key, value in expected.items():
        if key == "min_images":
            observed = actual["image_count"]
            ok = observed >= value
        elif key == "expect_indexable":
            observed = {"meta_robots": actual["meta_robots"], "x_robots_tag": audit.get("x_robots_tag", [])}
            tokens = {x.strip().lower() for line in observed["meta_robots"] for x in line.split(",")}
            # Scoped HTTP directives are conservatively counted as blockers.
            header_block = any(re.search(r"(?:^|[,:\s])(?:noindex|none)(?:$|[,\s])", line, re.I) for line in observed["x_robots_tag"])
            ok = (not bool(tokens & {"noindex", "none"}) and not header_block) == value
        elif key == "final_url":
            observed = audit.get("final_url")
            ok = observed == value
        else:
            observed = actual[key]
            ok = observed == ([value] if key in ("title", "description", "canonical") else value)
        checks.append({"code": key, "expected": value, "actual": observed, "status": "pass" if ok else "error"})
    return {"status": "pass" if all(c["status"] == "pass" for c in checks) else "fail",
            "checks": checks, "http_status": 200, "final_url": audit.get("final_url"),
            "scope": "Exact metadata comparison against supplied expectations; indexability refers only to observed generic meta and HTTP directives, not actual indexing."}
