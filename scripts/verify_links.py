"""Crawl the site and report broken internal links, assets and API responses.

Starts the application on a free port, walks every public route plus the whole catalogue,
extracts every internal href/src/form action, requests each one and prints a report.
Exits non-zero when something is broken, so it can gate a release.

Usage:
    python scripts/verify_links.py
    python scripts/verify_links.py --base-url http://127.0.0.1:8000   # against a running server
    python scripts/verify_links.py --include-external                 # also check external hosts
"""
from __future__ import annotations

import argparse
import os
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

SEED_PATHS = [
    "/", "/travel", "/experiences", "/nightlife", "/business", "/destinations",
    "/destinations/dubai", "/destinations/sri-lanka", "/destinations/morocco",
    "/explore", "/search", "/flights", "/private-jets", "/visas", "/passport-atlas",
    "/concierge", "/membership", "/about", "/journal", "/journal/reading-charter-terms",
    "/request", "/privacy", "/terms", "/office", "/not-a-real-page",
    "/contact", "/how-it-works", "/faq", "/partners", "/services", "/request-status", "/cookies",
    "/accessibility", "/cancellation-policy",
]

SKIP_PREFIXES = ("mailto:", "tel:", "javascript:", "data:", "https://fonts.", "#")


class Collector(HTMLParser):
    """Collect hrefs, sources, form actions and element ids from a page."""

    def __init__(self) -> None:
        super().__init__()
        self.links: set[str] = set()
        self.assets: set[str] = set()
        self.forms: set[tuple[str, str]] = set()
        self.ids: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = {name: (value or "") for name, value in attrs}
        if values.get("id"):
            self.ids.append(values["id"])
        if tag == "a" and values.get("href"):
            self.links.add(values["href"])
        if tag in {"img", "source", "script"} and values.get("src"):
            self.assets.add(values["src"])
        if tag in {"source", "img"} and values.get("srcset"):
            for candidate in values["srcset"].split(","):
                url = candidate.strip().split(" ")[0]
                if url:
                    self.assets.add(url)
        if tag == "link" and values.get("href"):
            self.assets.add(values["href"])
        if tag == "form" and values.get("action"):
            self.forms.add((values["action"], values.get("method", "get").lower()))


def free_port(preferred: int) -> int:
    with socket.socket() as probe:
        try:
            probe.bind(("127.0.0.1", preferred))
            return preferred
        except OSError:
            probe.bind(("127.0.0.1", 0))
            return probe.getsockname()[1]


def wait_for_server(base: str, timeout: float = 45.0) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(f"{base}/api/health", timeout=2) as response:
                if response.status == 200:
                    return True
        except Exception:
            time.sleep(0.4)
    return False


def fetch(base: str, path: str) -> tuple[int, str]:
    url = path if path.startswith("http") else urllib.parse.urljoin(base, path)
    request = urllib.request.Request(url, headers={"User-Agent": "TPO-LinkCheck/1.0"})
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            return response.status, response.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        return exc.code, ""
    except Exception as exc:  # network-level failure
        return 0, f"{type(exc).__name__}: {exc}"


EXPECTED_404 = {
    "/not-a-real-page", "/experience/not-real", "/destinations/unknown",
    "/journal/unknown", "/api/facets/nope",
}

EDGE_PATHS = [
    "/explore?page=999", "/explore?page=abc", "/collections/cars?seats=abc",
    "/collections/cars?vehicle_class=NoSuchClass", "/collections/villas?bedrooms=",
    "/search?q=", "/search?q=%3Cscript%3E", "/destinations/unknown", "/journal/unknown",
    "/experience/not-real", "/request?item=not-real", "/office?ref=TPO-NOPE",
    "/collections/cars?sort=../../etc/passwd", "/api/catalog?category=nope", "/api/facets/nope",
    "/api/search?q=%00", "/collections/restaurants?area=DIFC&cuisine=Italian",
]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="")
    parser.add_argument("--port", type=int, default=8333)
    parser.add_argument("--include-external", action="store_true")
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args()

    server = None
    if args.base_url:
        base = args.base_url.rstrip("/")
    else:
        port = free_port(args.port)
        base = f"http://127.0.0.1:{port}"
        # Auditing must never read or write the operator's real queue file.
        server = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(port)],
            cwd=str(ROOT), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            env={**os.environ, "TPO_DB_PATH": str(Path(tempfile.gettempdir()) / "tpo_linkcheck.sqlite3")})
        if not wait_for_server(base):
            print("server did not start", file=sys.stderr)
            if server:
                server.kill()
            return 2

    problems: list[str] = []
    try:
        from app import catalog
        from app.taxonomy import CATEGORY_LABELS

        seeds = list(SEED_PATHS) + EDGE_PATHS
        seeds += [f"/collections/{slug}" for slug in CATEGORY_LABELS]
        seeds += [f"/experience/{item.id}" for item in catalog.ALL]
        seeds += ["/api/health", "/api/catalog?limit=3", "/api/search?q=villa", "/api/facets/yachts",
                  "/robots.txt", "/sitemap.xml"]

        seen_pages: set[str] = set()
        checked_assets: set[str] = set()
        queued: set[str] = set(seeds)

        while queued:
            path = queued.pop()
            if path in seen_pages:
                continue
            seen_pages.add(path)
            status, body = fetch(base, path)
            if status != 200 and not (path in EXPECTED_404 and status == 404):
                problems.append(f"HTTP {status} for {path}")
                continue

            collector = Collector()
            collector.feed(body)
            duplicates = sorted({value for value in collector.ids if collector.ids.count(value) > 1})
            if duplicates:
                problems.append(f"duplicate id on {path}: {', '.join(duplicates)}")

            for link in collector.links:
                if link.startswith(SKIP_PREFIXES):
                    continue
                if link.startswith("http") and base not in link:
                    if args.include_external:
                        external_status, _ = fetch(base, link)
                        if external_status == 0 or external_status >= 400:
                            problems.append(f"HTTP {external_status} external {link} (from {path})")
                    continue
                target = link.split("#")[0]
                if target and target not in seen_pages:
                    queued.add(target)

            for asset in collector.assets:
                if asset in checked_assets or asset.startswith(("http://", "https://", "data:", "//")):
                    continue
                checked_assets.add(asset)
                asset_status, _ = fetch(base, asset)
                if asset_status == 0 or asset_status >= 400:
                    problems.append(f"HTTP {asset_status} asset {asset} (from {path})")

            for action, method in collector.forms:
                if action.startswith(SKIP_PREFIXES) or action.startswith("http"):
                    continue
                action_status, _ = fetch(base, action)
                if action_status == 0 or action_status == 404:
                    problems.append(f"HTTP {action_status} form action {action} (from {path})")
                elif method != "get" and action_status >= 400 and action_status != 405:
                    # A POST-only endpoint answers GET with 405, which proves the route exists.
                    problems.append(f"HTTP {action_status} form action {action} [{method}] (from {path})")

        if not args.quiet:
            print(f"pages checked: {len(seen_pages)}")
            print(f"assets checked: {len(checked_assets)}")
        print(f"link problems: {len(problems)}")
        for problem in problems:
            print(" -", problem)
        return 1 if problems else 0
    finally:
        if server:
            server.terminate()
            try:
                server.wait(timeout=10)
            except subprocess.TimeoutExpired:
                server.kill()


if __name__ == "__main__":
    raise SystemExit(main())

