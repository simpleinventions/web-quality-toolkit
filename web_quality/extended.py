"""Static extended HTML observations. No rendering or linked resource retrieval."""
import json
import re
from collections import Counter
from html.parser import HTMLParser
from . import audit_html
from .publication import absolute_url

class ExtendedPage(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tags = Counter()
        self.meta = []
        self.links = []
        self.images = []
        self.controls = []
        self.label_ids = set()
        self.ids = Counter()
        self.headings = []
        self.scripts = []
        self.script = None
        self.hidden = []
        self.words = 0

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        self.tags[tag] += 1
        if a.get("id"):
            self.ids[a["id"]] += 1
        if tag == "meta":
            self.meta.append(a)
        if tag == "link":
            self.links.append(a)
        if tag == "img":
            self.images.append(a)
        if tag == "label" and a.get("for"):
            self.label_ids.add(a["for"])
        if tag in ("input", "select", "textarea") and (a.get("type") or "").lower() not in ("hidden", "submit", "reset", "button", "image"):
            self.controls.append(a)
        if tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            self.headings.append(int(tag[1]))
        if tag == "script" and (a.get("type") or "").lower().strip() == "application/ld+json":
            self.script = []
        if tag in ("script", "style", "head", "template", "noscript"):
            self.hidden.append(tag)

    def handle_endtag(self, tag):
        if tag == "script" and self.script is not None:
            self.scripts.append("".join(self.script))
            self.script = None
        if self.hidden and self.hidden[-1] == tag:
            self.hidden.pop()

    def handle_data(self, data):
        if self.script is not None:
            self.script.append(data)
        if not self.hidden:
            self.words += len(re.findall(r"\b\w+\b", data))

def parse(html):
    if len(html.encode("utf-8")) > 500000:
        raise ValueError("HTML exceeds 500 KB")
    p = ExtendedPage()
    p.feed(html)
    p.close()
    return p

def structured(p):
    invalid, types = 0, set()
    for raw in p.scripts:
        try:
            obj = json.loads(raw, parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))
            if not isinstance(obj, (dict, list)):
                raise ValueError("Expected object or array")
            stack = [obj]
            while stack:
                node = stack.pop()
                if isinstance(node, dict):
                    values = node.get("@type", [])
                    for value in values if isinstance(values, list) else [values]:
                        if isinstance(value, str):
                            types.add(value[:200])
                    stack.extend(node.values())
                elif isinstance(node, list):
                    stack.extend(node)
        except (ValueError, RecursionError):
            invalid += 1
    return {"status": "fail" if invalid else "observed" if p.scripts else "not_found",
            "blocks": len(p.scripts), "invalid_blocks": invalid, "types": sorted(types)[:100],
            "scope": "JSON syntax and observed @type only; not Schema.org or rich-result validation"}

def hreflang(p):
    entries = [(a.get("hreflang") or "", a.get("href") or "") for a in p.links if "alternate" in (a.get("rel") or "").lower().split() and "hreflang" in a]
    bad = sum(not re.fullmatch(r"(?:[a-zA-Z]{2,3}(?:-[a-zA-Z0-9]{2,8})*|x-default)", lang, re.I) or not absolute_url(url) for lang, url in entries)
    duplicate = sum(n > 1 for n in Counter(lang.lower() for lang, _ in entries).values())
    return {"status": "fail" if bad or duplicate else "observed" if entries else "not_found",
            "count": len(entries), "invalid_count": bad, "duplicate_language_count": duplicate,
            "entries": [{"language": lang[:100], "url": url[:2048]} for lang, url in entries[:50]],
            "scope": "Basic syntax only; language registry, reciprocal links and target availability not checked"}

def social(p):
    tags = {}
    for a in p.meta:
        key = (a.get("property") or a.get("name") or "").lower()
        if key.startswith(("og:", "twitter:")) and len(tags) < 100:
            tags.setdefault(key[:100], []).append((a.get("content") or "")[:2048])
    missing = [k for k in ("og:title", "og:description", "og:image", "og:url") if not any(tags.get(k, []))]
    return {"status": "observed", "tags": {k: v[:10] for k, v in tags.items()}, "missing_common_og": missing,
            "scope": "Metadata presence only; image fetch and platform preview not checked"}

def accessibility(p):
    candidates = sum(not (a.get("aria-label") or a.get("aria-labelledby") or a.get("id") in p.label_ids) for a in p.controls)
    return {"status": "observed", "images_without_alt": sum(a.get("alt") is None for a in p.images),
            "controls_without_explicit_label_hint": candidates, "duplicate_ids": sum(n > 1 for n in p.ids.values()),
            "main_elements": p.tags["main"], "scope": "Static hints only; wrapping labels, computed accessible names, keyboard use and WCAG conformance not evaluated"}

def content(p):
    return {"status": "observed", "approximate_word_count": p.words, "heading_counts": {f"h{i}": p.tags[f"h{i}"] for i in range(1, 7)},
            "heading_level_jumps": sum(b > a + 1 for a, b in zip(p.headings, p.headings[1:])),
            "links": p.tags["a"], "paragraphs": p.tags["p"],
            "scope": "Source HTML text estimate, not rendered visibility or content quality judgment"}

SECTIONS = {"structured_data": structured, "hreflang": hreflang, "social_metadata": social, "accessibility": accessibility, "content": content}

def extended_report(html, section):
    p = parse(html)
    if section == "page":
        return {"status": "observed", "seo": audit_html(html), **{key: fn(p) for key, fn in SECTIONS.items()}, "scope": "Static HTML only"}
    return SECTIONS[section](p)

def compare_pages(before_html, after_html):
    if len(before_html.encode("utf-8")) + len(after_html.encode("utf-8")) > 500000:
        raise ValueError("Combined HTML exceeds 500 KB")
    before, after = extended_report(before_html, "page"), extended_report(after_html, "page")
    old = {c["code"]: c for c in before["seo"]["checks"]}
    changes = [{"code": c["code"], "before": old[c["code"]], "after": c} for c in after["seo"]["checks"] if c != old[c["code"]]]
    return {"status": "observed", "seo_changes": changes, "changed_sections": [k for k in SECTIONS if before[k] != after[k]], "scope": "Static comparison, not a ranking prediction"}

def llms_report(text):
    lines = text.lstrip("\ufeff").splitlines()
    headings = [line[2:].strip() for line in lines if line.startswith("# ")]
    sections = sum(line.startswith("## ") for line in lines)
    links = sum(bool(re.match(r"^\s*[-*]\s+\[[^\]]+\]\([^)]+\)", line)) for line in lines)
    return {"status": "observed", "h1_count": len(headings), "title": headings[0][:300] if headings else None,
            "section_count": sections, "markdown_link_count": links,
            "scope": "Informal llms.txt format hints only; not a crawler directive or proof of AI usage"}
