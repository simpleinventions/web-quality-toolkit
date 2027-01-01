"""Deterministic checks for supplied HTML; no network access."""
from html.parser import HTMLParser
from urllib.parse import urlsplit

class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.titles=[]; self.title=None; self.meta=[]; self.links=[]; self.images=[]; self.lang=None; self.h1=0
    def handle_starttag(self, tag, attrs):
        a=dict(attrs)
        if tag=='html': self.lang=a.get('lang')
        elif tag=='title': self.title=[]
        elif tag=='meta': self.meta.append(a)
        elif tag=='link': self.links.append(a)
        elif tag=='img': self.images.append(a)
        elif tag=='h1': self.h1+=1
    def handle_data(self, data):
        if self.title is not None: self.title.append(data)
    def handle_endtag(self, tag):
        if tag=='title' and self.title is not None:
            self.titles.append(''.join(self.title).strip()); self.title=None

def audit_html(html: str, expect_indexable: bool = True, min_images: int = 0) -> dict:
    if len(html)>2_000_000: raise ValueError('HTML exceeds 2 million characters')
    if min_images<0: raise ValueError('min_images must be nonnegative')
    p=Page(); p.feed(html); p.close(); checks=[]
    def check(code, ok, actual, severity='error'):
        checks.append(dict(code=code,status='pass' if ok else severity,actual=actual))
    def meta(name):
        return [(a.get('content') or '').strip() for a in p.meta if (a.get('name') or '').lower()==name]
    def absolute_http(s):
        try:
            u=urlsplit(s or ''); return u.scheme in ('http','https') and bool(u.hostname) and not u.username and not u.password
        except ValueError: return False
    check('title',len(p.titles)==1 and bool(p.titles[0]),p.titles)
    desc=meta('description'); check('description',len(desc)==1 and bool(desc[0]),desc)
    canonical=[a.get('href') for a in p.links if 'canonical' in (a.get('rel') or '').lower().split()]
    check('canonical',len(canonical)==1 and absolute_http(canonical[0]),canonical,'warning')
    robots=meta('robots'); tokens={t.strip().lower() for x in robots for t in x.split(',')}
    check('meta_robots',not expect_indexable or not bool(tokens & {'noindex','none'}),robots)
    check('html_lang',bool((p.lang or '').strip()),p.lang,'warning')
    check('h1',p.h1==1,p.h1,'warning')
    check('image_count',len(p.images)>=min_images,len(p.images))
    missing=[i for i,a in enumerate(p.images,1) if a.get('alt') is None]
    check('image_alt_attribute',not missing,missing)
    missing_src=[i for i,a in enumerate(p.images,1) if not (a.get('src') or '').strip() and not (a.get('srcset') or '').strip()]
    check('image_source',not missing_src,missing_src,'warning')
    return {'status':'fail' if any(c['status']=='error' for c in checks) else 'pass_with_warnings' if any(c['status']=='warning' for c in checks) else 'pass','checks':checks,'scope':'supplied HTML only; no HTTP, rendering, actual indexability or WCAG compliance verification'}
