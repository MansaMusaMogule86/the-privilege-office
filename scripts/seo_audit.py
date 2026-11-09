"""Technical SEO audit of every crawlable public URL.

Checks per page: status, robots directive, canonical, title/description presence, length and duplication,
exactly one <h1>, image alt text, JSON-LD parse validity, internal broken links, sitemap coverage and
orphan pages (in sitemap but not linked). Exits non-zero on any error-level finding so CI can gate on it.

Run: python scripts/seo_audit.py [--json report.json]
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app, base_url  # noqa: E402

client = TestClient(app, follow_redirects=False)


def crawl():
    pages, links_in, queue, seen = {}, defaultdict(set), ["/"], set()
    while queue:
        url = queue.pop()
        if url in seen:
            continue
        seen.add(url)
        response = client.get(url)
        pages[url] = response
        if response.status_code in (301, 302, 307, 308):
            target = response.headers["location"]
            if target.startswith("/"):
                links_in[target].add(url)
                queue.append(target)
            continue
        if "text/html" not in response.headers.get("content-type", ""):
            continue
        base_path = url.split("?")[0]
        pagination = [f"{base_path}?page={n}" for n in re.findall(r'href="\?page=(\d+)"', response.text)]
        for href in re.findall(r'href="(/[^"#?]*)', response.text) + pagination:
            if href.startswith(("/static", "/media", "/api")):
                continue
            links_in[href].add(url)
            if href not in seen:
                queue.append(href)
    return pages, links_in


def main() -> int:
    pages, links_in = crawl()
    index = client.get("/sitemap.xml").text
    sitemap = set()
    for child in re.findall(r"<loc>([^<]+)</loc>", index):
        sitemap |= set(re.findall(r"<loc>([^<]+)</loc>", client.get(child.replace(base_url(), "")).text))
    sitemap_paths = {loc.replace(base_url(), "") or "/" for loc in sitemap}
    findings = []
    titles, descriptions = defaultdict(list), defaultdict(list)

    def add(level, url, issue):
        findings.append({"level": level, "url": url, "issue": issue})

    indexable = []
    for url, response in pages.items():
        if response.status_code >= 400:
            add("error", url, f"HTTP {response.status_code} linked from {sorted(links_in[url])[:3]}")
            continue
        if response.status_code != 200 or "text/html" not in response.headers.get("content-type", ""):
            continue
        html = response.text
        robots = (re.search(r'name="robots" content="([^"]+)"', html) or [None, ""])[1]
        noindex = "noindex" in robots
        title = (re.search(r"<title>(.*?)</title>", html, re.S) or [None, ""])[1].strip()
        desc = (re.search(r'name="description" content="([^"]*)"', html) or [None, ""])[1]
        canonical = (re.search(r'rel="canonical" href="([^"]+)"', html) or [None, ""])[1]
        if not noindex:
            indexable.append(url)
            titles[title].append(url)
            descriptions[desc].append(url)
            if url not in sitemap_paths and not url.startswith("/experience/"):
                add("warning", url, "indexable page missing from sitemap")
        elif url in sitemap_paths:
            add("error", url, "noindex page listed in sitemap")
        if not title:
            add("error", url, "missing <title>")
        elif len(title) > 65:
            add("notice", url, f"title {len(title)} chars")
        if not desc:
            add("error", url, "missing meta description")
        elif not 50 <= len(desc) <= 170:
            add("notice", url, f"description {len(desc)} chars")
        if not canonical:
            add("error", url, "missing canonical")
        h1 = len(re.findall(r"<h1[\s>]", html))
        if h1 != 1:
            add("error", url, f"{h1} <h1> elements")
        for img in re.findall(r"<img\b[^>]*>", html):
            if "alt=" not in img:
                add("error", url, "image without alt attribute")
        for block in re.findall(r'<script type="application/ld\+json">(.*?)</script>', html, re.S):
            try:
                json.loads(block)
            except ValueError:
                add("error", url, "invalid JSON-LD")
    for title, urls in titles.items():
        if len(urls) > 1:
            add("warning", urls[0], f"duplicate title on {len(urls)} indexable pages: {title[:60]}")
    for _desc, urls in descriptions.items():
        if len(urls) > 3:
            add("notice", urls[0], f"description shared by {len(urls)} indexable pages")
    for path in sitemap_paths:
        if path not in links_in and path != "/":
            add("warning", path, "orphan: in sitemap but not linked internally")
        status = client.get(path).status_code
        if status != 200:
            add("error", path, f"sitemap URL returns {status}")
    levels = Counter(f["level"] for f in findings)
    summary = {"pages_crawled": len(pages), "indexable": len(indexable), "sitemap_urls": len(sitemap),
               "findings": dict(levels)}
    print(json.dumps(summary, indent=1))
    for finding in sorted(findings, key=lambda f: ["error", "warning", "notice"].index(f["level"]))[:60]:
        print(f"[{finding['level']}] {finding['url']}: {finding['issue']}")
    if "--json" in sys.argv:
        Path(sys.argv[sys.argv.index("--json") + 1]).write_text(json.dumps({"summary": summary, "findings": findings},
                                                                           indent=1))
    return 1 if levels.get("error") else 0


if __name__ == "__main__":
    raise SystemExit(main())
