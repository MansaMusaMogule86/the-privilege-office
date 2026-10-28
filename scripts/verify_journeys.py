"""Browser-level journey verification against a locally started server.

Starts the app with uvicorn on a free port, then exercises the critical journeys in a real
browser (Chromium via Playwright) and prints a pass/fail report. Exits non-zero if any
journey fails, so it can be used as a release gate.

Usage:
    python scripts/verify_journeys.py
    python scripts/verify_journeys.py --port 8123 --headed
"""
from __future__ import annotations

import argparse
import socket
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

RESULTS: list[tuple[str, bool, str]] = []


def record(name: str, ok: bool, detail: str = "") -> None:
    RESULTS.append((name, ok, detail))
    print(f"[{'PASS' if ok else 'FAIL'}] {name}{(' — ' + detail) if detail else ''}")


def free_port(preferred: int) -> int:
    with socket.socket() as probe:
        try:
            probe.bind(("127.0.0.1", preferred))
            return preferred
        except OSError:
            probe.bind(("127.0.0.1", 0))
            return probe.getsockname()[1]


def wait_for_server(url: str, timeout: float = 45.0) -> bool:
    import urllib.error
    import urllib.request

    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=2) as response:
                if response.status == 200:
                    return True
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            time.sleep(0.4)
    return False


def run_enquiry_journeys(page, base: str, note) -> None:
    """Enquiry dialog and concierge desk submission journeys."""
    page.goto(base, wait_until="load")
    page.click(".hero__actions [data-open-request]")
    page.wait_for_selector("#quick-enquiry", state="visible")
    page.click("#quick-enquiry button[type=submit]")
    page.wait_for_timeout(400)
    note("Empty enquiry form is blocked client-side",
         page.locator("#quick-enquiry .form-status").inner_text().strip() == "")
    page.fill("#quick-enquiry [name=name]", "Journey Test")
    page.fill("#quick-enquiry [name=email]", "journey@example.com")
    page.fill("#quick-enquiry [name=message]", "Please arrange a sunset yacht charter for six guests.")
    page.check("#quick-enquiry [name=consent]")
    page.click("#quick-enquiry button[type=submit]")
    page.wait_for_timeout(1600)
    status = page.locator("#quick-enquiry .form-status").inner_text()
    note("Enquiry submits and returns a reference", "TPO-" in status, status.strip()[:70])

    page.goto(f"{base}/concierge", wait_until="load")
    page.fill("#concierge-form textarea[name=brief]",
              "I need a private villa in Sri Lanka, flights from Dubai for four people, "
              "airport transfers and a yacht for Saturday with a budget of AED 25,000")
    page.click("[data-concierge-parse]")
    page.wait_for_selector("[data-concierge-review]:not([hidden])")
    destination = page.input_value("#concierge-form select[name=destination]")
    travellers = page.input_value("#concierge-form input[name=travellers]")
    services = page.locator("[data-concierge-services] input:checked").count()
    note("Concierge parser fills the review panel",
         destination == "Sri Lanka" and travellers == "4" and services >= 3,
         f"destination={destination} travellers={travellers} services={services}")
    page.fill("#concierge-form [name=name]", "Concierge Test")
    page.fill("#concierge-form [name=email]", "concierge@example.com")
    page.check("#concierge-form [name=consent]")
    page.click("#concierge-form button[type=submit]")
    page.wait_for_timeout(1600)
    concierge_status = page.locator("[data-concierge-submit-status]").inner_text()
    note("Concierge request submits with a reference", "TPO-" in concierge_status,
         concierge_status.strip()[:70])


def run_mobile_and_keyboard(context, page, base: str, note) -> None:
    """Responsive drawer and keyboard-accessibility journeys."""
    mobile = context.new_page()
    mobile.set_viewport_size({"width": 390, "height": 844})
    mobile.goto(base, wait_until="load")
    mobile.click("[data-mobile-toggle]")
    mobile.wait_for_timeout(450)
    note("Mobile drawer opens and links are visible",
         mobile.locator("#mobile-nav.is-open").count() > 0
         and mobile.locator("#mobile-nav a").first.is_visible())
    mobile.click("[data-mobile-close]")
    mobile.wait_for_timeout(350)
    note("Mobile drawer closes", mobile.locator("#mobile-nav.is-open").count() == 0)
    overflow = mobile.evaluate("document.documentElement.scrollWidth - window.innerWidth")
    note("No horizontal overflow at 390px", overflow <= 1, f"{overflow}px")
    mobile.close()

    page.keyboard.press("/")
    page.wait_for_timeout(350)
    note("Keyboard shortcut opens search", page.locator("#search-overlay.is-open").count() == 1)
    page.keyboard.type("yacht")
    page.wait_for_timeout(1000)
    note("Live search returns results", page.locator(".search-result").count() > 0)
    page.keyboard.press("Escape")
    page.wait_for_timeout(350)
    note("Escape closes the search overlay", page.locator("#search-overlay.is-open").count() == 0)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8111)
    parser.add_argument("--headed", action="store_true")
    args = parser.parse_args()

    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("playwright is not installed. Run: pip install -r requirements-dev.txt", file=sys.stderr)
        return 2

    port = free_port(args.port)
    base = f"http://127.0.0.1:{port}"
    server = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(port)],
        cwd=str(ROOT), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        if not wait_for_server(f"{base}/api/health"):
            print("server did not start", file=sys.stderr)
            return 2
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=not args.headed)
            context = browser.new_context(viewport={"width": 1440, "height": 900})
            page = context.new_page()
            console_errors: list[str] = []
            page.on("pageerror", lambda error: console_errors.append(str(error)))
            page.on("console", lambda message: console_errors.append(message.text)
                    if message.type == "error" else None)
            failed_requests: list[str] = []
            page.on("response", lambda response: failed_requests.append(f"{response.status} {response.url}")
                    if response.status >= 400 else None)

            page.goto(base, wait_until="load")
            body = page.inner_text("body").lower()
            record("Homepage loads with branding", "privilege" in body)
            record("Hero presents the brand statement", "a world of access" in body)
            record("Primary call to action is present",
                   page.locator(".hero__actions [data-open-request]").count() > 0)

            page.hover(".main-nav__item.has-mega >> nth=1")
            page.wait_for_timeout(500)
            record("Mega menu opens on hover", page.locator(".mega.is-open").count() > 0)
            if page.locator(".mega.is-open a").count():
                target = page.locator(".mega.is-open a").first.get_attribute("href")
                page.locator(".mega.is-open a").first.click()
                page.wait_for_load_state("load")
                record("Mega menu navigation resolves", page.url.endswith(target or ""), target or "")

            page.goto(f"{base}/collections/cars", wait_until="load")
            before = page.locator(".card").count()
            page.select_option("select[name=vehicle_class]", "Sport")
            page.wait_for_url("**vehicle_class=Sport**", timeout=15000)
            page.wait_for_load_state("load")
            after = page.locator(".card").count()
            record("Category filter narrows the results", 0 < after < before, f"{before} -> {after}")

            page.goto(f"{base}/experience/restaurants-nobu", wait_until="load")
            if page.locator(".gallery__thumb").count() > 1:
                page.locator(".gallery__thumb").nth(1).click()
                page.wait_for_timeout(400)
                counter = page.locator("[data-gallery-index]").inner_text().strip()
                active = page.locator(".gallery__frame.is-active").count()
                record("Gallery advances to the second frame", counter == "2" and active == 1,
                       f"counter={counter} activeFrames={active}")
            else:
                record("Gallery advances to the second frame", False, "no gallery frames")
            run_enquiry_journeys(page, base, record)
            run_mobile_and_keyboard(context, page, base, record)

            page.goto(f"{base}/visas", wait_until="load")
            record("Photo workspace states it stays in the browser",
                   "nothing is uploaded" in page.inner_text("#photo-studio").lower())

            page.goto(f"{base}/office", wait_until="load")
            office_text = page.inner_text("body").lower()
            record("Office desk remains restricted",
                   "access not configured" in office_text or "authorised personnel" in office_text)

            record("No console errors during the journeys", not console_errors,
                   console_errors[0][:110] if console_errors else "")
            record("No failed network requests", not failed_requests,
                   failed_requests[0][:110] if failed_requests else "")
            browser.close()
    finally:
        server.terminate()
        try:
            server.wait(timeout=10)
        except subprocess.TimeoutExpired:
            server.kill()

    failed = [name for name, ok, _ in RESULTS if not ok]
    print(f"\n{len(RESULTS) - len(failed)}/{len(RESULTS)} journeys passed")
    if failed:
        print("Failed journeys:")
        for name in failed:
            print(" -", name)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


