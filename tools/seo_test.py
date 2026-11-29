# Automated SEO regression tests for m3lomat-momt3a.org
# File-based checks (no server needed): run `python tools/seo_test.py` from repo root.
import json, re, os, sys, glob
import xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOMAIN = "https://m3lomat-momt3a.org"
fails, warns = [], []


def fail(msg):
    fails.append(msg)


def warn(msg):
    warns.append(msg)


def read(fname):
    return open(os.path.join(ROOT, fname), encoding="utf-8").read()


def loc_to_file(loc):
    if loc == DOMAIN + "/":
        return "index.html"
    m = re.match(re.escape(DOMAIN) + r"/(.+)$", loc)
    return m.group(1) if m else None


def head(html):
    m = re.search(r"<head>(.*?)</head>", html, re.S)
    return m.group(1) if m else html[:8000]


def check_page(fname, loc):
    """Every sitemap URL must exist, be canonical, and carry core metadata."""
    if not os.path.exists(os.path.join(ROOT, fname)):
        fail(f"sitemap URL has no file: {fname}")
        return
    html = read(fname)
    h = head(html)
    can = re.search(r'<link rel="canonical" href="([^"]+)"', h)
    if not can:
        fail(f"{fname}: missing canonical")
    elif can.group(1) != loc:
        fail(f"{fname}: canonical {can.group(1)} != sitemap loc {loc}")
    if not re.search(r"<title>[^<]{5,}</title>", h):
        fail(f"{fname}: missing/short <title>")
    if not re.search(r'<meta name="description" content="[^"]{20,}"', h):
        fail(f"{fname}: missing/short meta description")
    if re.search(r'<meta name="robots"[^>]*noindex', h, re.I):
        fail(f"{fname}: accidental noindex")
    h1s = re.findall(r"<h1[\s>]", html)
    if len(h1s) != 1:
        warn(f"{fname}: {len(h1s)} <h1> elements (expected 1)")
    for m in re.findall(r'<script type="application/ld\+json">(.*?)</script>', html, re.S):
        try:
            json.loads(m)
        except Exception as e:
            fail(f"{fname}: invalid JSON-LD ({e})")


def main():
    # ---- robots.txt ----
    robots = read("robots.txt")
    if "Sitemap: https://m3lomat-momt3a.org/sitemap.xml" not in robots:
        fail("robots.txt: missing sitemap declaration")
    if re.search(r"Disallow:\s*/\s*$", robots, re.M):
        fail("robots.txt: blocks entire site")

    # ---- sitemap.xml ----
    sm = read("sitemap.xml")
    tree = ET.parse(os.path.join(ROOT, "sitemap.xml"))
    ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    locs = [e.text for e in tree.getroot().findall("s:url/s:loc", ns)]
    if not locs:
        fail("sitemap.xml: no URLs found")
    dupes = {x for x in locs if locs.count(x) > 1}
    if dupes:
        fail(f"sitemap.xml: duplicate locs {sorted(dupes)[:3]}")
    for loc in locs:
        if not loc.startswith(DOMAIN):
            fail(f"sitemap.xml: non-canonical host {loc}")
    bad_lm = [u for u, lm in
              re.findall(r"<loc>([^<]+)</loc>\s*<lastmod>([^<]+)</lastmod>", sm)
              if not re.match(r"\d{4}-\d{2}-\d{2}$", lm)]
    if bad_lm:
        fail(f"sitemap.xml: invalid lastmod dates {bad_lm[:3]}")

    # ---- every sitemap URL: file + canonical + metadata ----
    for loc in locs:
        f = loc_to_file(loc)
        if f:
            check_page(f, loc)

    # ---- redirect stubs: old article-N.html -> slug ----
    for f in glob.glob(os.path.join(ROOT, "article-*.html")):
        html = read(os.path.basename(f))
        can = re.search(r'<link rel="canonical" href="' + re.escape(DOMAIN) + r'/([^"]+)"', html)
        if not can:
            fail(f"{os.path.basename(f)}: stub missing canonical")
            continue
        if not os.path.exists(os.path.join(ROOT, can.group(1))):
            fail(f"{os.path.basename(f)}: redirects to missing {can.group(1)}")
        if DOMAIN + "/" + can.group(1) not in locs:
            warn(f"{os.path.basename(f)}: redirect target not in sitemap")
        if DOMAIN + "/" + os.path.basename(f) in locs:
            fail(f"{os.path.basename(f)}: redirecting URL still in sitemap")

    # ---- internal links integrity (sample of generated pages) ----
    sample = (["index.html", "articles.html", "videos.html", "videos-9.html",
               "facts.html", "books.html", "books-en.html"] +
              [os.path.basename(p) for p in
               sorted(glob.glob(os.path.join(ROOT, "*.html"))) if
               re.match(r"(article-|book-ar-|book-en-)", os.path.basename(p))][:30])
    for f in sample:
        if not os.path.exists(os.path.join(ROOT, f)):
            continue
        for href in re.findall(r'href="([^"#?]+\.html)(?:#[^"]*)?"', read(f)):
            if href.startswith("http"):
                continue
            if not os.path.exists(os.path.join(ROOT, href)):
                fail(f"{f}: broken internal link -> {href}")

    # ---- homepage: initial HTML must contain real content ----
    idx = read("index.html")
    if re.search(r'<link rel="canonical" href="([^"]+)"', idx).group(1) != DOMAIN + "/":
        fail("index.html: homepage canonical must be the apex root")
    for grid in ("videoGrid", "factsGrid", "articleGrid", "videoLinks"):
        m = re.search(r'<!--PRERENDER:' + grid + r'-->(.*?)<!--/PRERENDER:' + grid + r'-->',
                      idx, re.S)
        if not m or len(m.group(1).strip()) < 200:
            fail(f"index.html: {grid} not prerendered")

    # ---- rss.xml ----
    try:
        ET.parse(os.path.join(ROOT, "rss.xml"))
    except Exception as e:
        fail(f"rss.xml: invalid XML ({e})")

    # ---- generated pages must not expose raw template artifacts ----
    for f in ("videos.html", "facts.html", "articles.html"):
        if re.search(r"\{title\}|\{desc\}|\{page\}", read(f)):
            fail(f"{f}: unformatted template placeholders")

    print(f"checked {len(locs)} sitemap URLs, {len(sample)} pages for link integrity")
    for w in warns:
        print("WARN:", w)
    if fails:
        print(f"\n{len(fails)} FAILURES:")
        for x in fails[:40]:
            print("FAIL:", x)
        sys.exit(1)
    print("ALL CHECKS PASSED")


if __name__ == "__main__":
    main()
