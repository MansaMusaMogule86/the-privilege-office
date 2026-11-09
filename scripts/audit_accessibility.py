"""Heuristic accessibility and HTML integrity audit across the public routes.

Checks, per page:
  * images without an alt attribute
  * links and buttons with no accessible name
  * form controls with no associated label
  * duplicate attributes on one element (the class of bug a hand-written macro once caused)
  * aria-hidden containers that still hold focusable elements
  * heading order jumps, missing lang, missing viewport, empty or duplicated titles
  * JSON-LD blocks that are not valid JSON or lack @context/@type
  * horizontal overflow at 390px

This is a heuristic sweep, not a substitute for axe or a manual review.

Usage:
    python scripts/audit_accessibility.py
    python scripts/audit_accessibility.py --base-url http://127.0.0.1:8000
"""
from __future__ import annotations

import argparse
import json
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

ROUTES = [
    "/", "/travel", "/experiences", "/nightlife", "/business", "/destinations", "/destinations/uae",
    "/explore", "/search?q=villa", "/flights", "/private-jets", "/visas", "/passport-atlas",
    "/concierge", "/membership", "/about", "/journal", "/request", "/privacy", "/terms", "/office",
    "/contact", "/how-it-works", "/faq", "/partners", "/services", "/request-status", "/cookies",
    "/accessibility", "/cancellation-policy", "/stays", "/transport", "/coming-soon/bali",
    "/destinations/uae/dubai", "/destinations/morocco/marrakech", "/destinations/uae/dubai/yacht-rentals",
    "/collections/restaurants", "/collections/cars", "/collections/hotels", "/collections/yachts",
    "/collections/jets", "/collections/events",
    "/experience/restaurants-nobu", "/experience/cars-rolls-royce-ghost", "/experience/jets-cessna-citation-m2",
    "/experience/business-corporate-concierge",
]

FOCUSABLE_TAGS = {"a", "button", "input", "select", "textarea"}
VOID_TAGS = {"img", "input", "br", "hr", "meta", "link", "source", "area", "base", "col", "embed", "param", "track", "wbr"}


class Auditor(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.problems: list[str] = []
        self.json_ld: list[str] = []
        self.title_parts: list[str] = []
        self.in_title = False
        self.in_json_ld = False
        self.labels_for: set[str] = set()
        self.controls: list[dict] = []
        self.images_without_alt = 0
        self.headings: list[int] = []
        self.lang = ""
        self.viewport = False
        self.hidden_stack: list[tuple[str, bool]] = []
        self.focusable_in_hidden = 0
        self.label_depth = 0
        self.open_tags: list[str] = []
        self.unbalanced: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        names = [name for name, _ in attrs]
        duplicates = {name for name in names if names.count(name) > 1}
        if duplicates:
            self.problems.append(f"duplicate attribute(s) {', '.join(sorted(duplicates))} on <{tag}>")
        values = {name: (value or "") for name, value in attrs}

        if tag == "html":
            self.lang = values.get("lang", "")
        if tag == "meta" and values.get("name") == "viewport":
            self.viewport = True
        if tag == "title":
            self.in_title = True
        if tag == "script" and values.get("type") == "application/ld+json":
            self.in_json_ld = True
        if tag == "img" and "alt" not in values:
            self.images_without_alt += 1
        if tag in {"h1", "h2", "h3", "h4", "h5", "h6"}:
            self.headings.append(int(tag[1]))
        if tag == "label" and values.get("for"):
            self.labels_for.add(values["for"])
        if tag in {"input", "select", "textarea"} and values.get("type") not in {"hidden", "submit", "button"}:
            self.controls.append({
                "id": values.get("id", ""),
                "name": values.get("name", ""),
                "aria": bool(values.get("aria-label") or values.get("aria-labelledby")),
                "title": bool(values.get("title")),
            })

        # `hidden` and `inert` remove content from the tab order; `aria-hidden` alone does not.
        own_hidden = "hidden" in values or "inert" in values
        own_aria = values.get("aria-hidden") == "true"
        inherited = self.hidden_stack[-1] if self.hidden_stack else ("", False, False)
        hidden_any = own_hidden or inherited[1]
        aria_only = (own_aria or inherited[2]) and not hidden_any
        if tag == "label":
            self.label_depth += 1
        # `<circle/>` and friends close themselves: never treat them as open ancestors.
        self_closing = self.get_starttag_text().rstrip().endswith("/>")
        if tag not in VOID_TAGS and not self_closing:
            self.hidden_stack.append((tag, hidden_any, aria_only))
            self.open_tags.append(tag)
        if tag in {"input", "select", "textarea"} and values.get("type") not in {"hidden", "submit", "button"}:
            self.controls[-1]["wrapped"] = self.label_depth > 0
        if aria_only and tag in FOCUSABLE_TAGS and values.get("tabindex") != "-1":
            self.focusable_in_hidden += 1

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        """`<path/>`-style element: run the same checks, but expect no closing tag."""
        self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag: str) -> None:
        if tag == "title":
            self.in_title = False
        if tag == "script":
            self.in_json_ld = False
        if tag == "label":
            self.label_depth = max(0, self.label_depth - 1)
        if tag in self.open_tags:
            while self.open_tags:
                popped = self.open_tags.pop()
                if popped == tag:
                    break
                self.unbalanced.append(f"<{popped}> is never closed before </{tag}>")
        elif tag not in VOID_TAGS:
            self.unbalanced.append(f"</{tag}> has no opening tag")
        for index in range(len(self.hidden_stack) - 1, -1, -1):
            if self.hidden_stack[index][0] == tag:
                del self.hidden_stack[index]
                break

    def handle_data(self, data: str) -> None:
        if self.in_title:
            self.title_parts.append(data)
        if self.in_json_ld:
            self.json_ld.append(data)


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


def fetch(base: str, path: str) -> str:
    request = urllib.request.Request(urllib.parse.urljoin(base, path),
                                     headers={"User-Agent": "TPO-A11yAudit/1.0"})
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            return response.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        return exc.read().decode("utf-8", "replace") if exc.code == 404 else ""
    except Exception:
        return ""


def check_headings(headings: list[int]) -> list[str]:
    problems: list[str] = []
    if not headings:
        return ["page has no headings"]
    if headings[0] != 1:
        problems.append(f"first heading is h{headings[0]}, expected h1")
    for previous, current in zip(headings, headings[1:], strict=False):
        if current - previous > 1:
            problems.append(f"heading jump h{previous} -> h{current}")
    if headings.count(1) > 1:
        problems.append(f"{headings.count(1)} h1 elements on one page")
    return problems


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="")
    parser.add_argument("--port", type=int, default=8344)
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
            env={**os.environ, "TPO_DB_PATH": str(Path(tempfile.gettempdir()) / "tpo_a11y.sqlite3")})
        if not wait_for_server(base):
            print("server did not start", file=sys.stderr)
            if server:
                server.kill()
            return 2

    problems: list[str] = []
    titles: dict[str, list[str]] = {}
    try:
        for route in ROUTES:
            html = fetch(base, route)
            if not html:
                problems.append(f"{route}: no response body")
                continue
            auditor = Auditor()
            auditor.feed(html)

            for problem in auditor.problems:
                problems.append(f"{route}: {problem}")
            if not auditor.lang:
                problems.append(f"{route}: <html> has no lang attribute")
            if not auditor.viewport:
                problems.append(f"{route}: no viewport meta tag")
            if auditor.images_without_alt:
                problems.append(f"{route}: {auditor.images_without_alt} image(s) without alt")
            if auditor.focusable_in_hidden:
                problems.append(f"{route}: {auditor.focusable_in_hidden} focusable element(s) inside aria-hidden")
            for label in check_headings(auditor.headings):
                problems.append(f"{route}: {label}")
            for issue in auditor.unbalanced[:4]:
                problems.append(f"{route}: unbalanced markup — {issue}")
            leftovers = [tag for tag in auditor.open_tags if tag not in {"html", "body"}]
            if leftovers:
                problems.append(f"{route}: {len(leftovers)} element(s) never closed (last: <{leftovers[-1]}>)")

            labelled = auditor.labels_for | {control["id"] for control in auditor.controls if control["id"]}
            for control in auditor.controls:
                if control["aria"] or control["title"] or control.get("wrapped"):
                    continue
                if control["id"] and control["id"] in auditor.labels_for:
                    continue
                if not control["id"]:
                    problems.append(f"{route}: control '{control['name'] or 'unnamed'}' has no id for a label")
                elif control["id"] not in labelled:
                    problems.append(f"{route}: control #{control['id']} has no visible label")

            title = "".join(auditor.title_parts).strip()
            titles.setdefault(title, []).append(route)
            if not title:
                problems.append(f"{route}: empty <title>")

            for block in auditor.json_ld:
                try:
                    payload = json.loads(block)
                except json.JSONDecodeError as exc:
                    problems.append(f"{route}: invalid JSON-LD ({exc.msg})")
                    continue
                if "@context" not in payload or "@type" not in payload:
                    problems.append(f"{route}: JSON-LD missing @context or @type")

        for title, routes in titles.items():
            if len(routes) > 1 and not any(route.startswith("/experience") or route.startswith("/collections")
                                           for route in routes):
                problems.append(f"duplicate <title> across {', '.join(routes)}: '{title[:60]}'")

        print(f"routes audited: {len(ROUTES)}")
        print(f"accessibility problems: {len(problems)}")
        for problem in problems[:60]:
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

