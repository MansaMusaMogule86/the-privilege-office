"""Capture browser screenshots of key routes for visual QA.

Usage:
    python scripts/capture_screenshots.py --base-url http://127.0.0.1:8000 --out docs/screenshots/latest
    python scripts/capture_screenshots.py --out docs/screenshots/baseline --tag baseline --only home,listing

Requires: pip install -r requirements-dev.txt && python -m playwright install chromium
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# name -> route. Keep this list aligned with docs/QA_REPORT.md coverage.
ROUTES: dict[str, str] = {
    "home": "/",
    "destinations": "/destinations",
    "destination-dubai": "/destinations/uae/dubai",
    "destination-sri-lanka": "/destinations/sri-lanka",
    "nightlife-hub": "/nightlife",
    "listing-restaurants": "/collections/restaurants",
    "listing-cars": "/collections/cars",
    "listing-hotels": "/collections/hotels",
    "listing-yachts": "/collections/yachts",
    "listing-jets": "/collections/jets",
    "listing-water": "/collections/water",
    "detail-venue": "/experience/restaurants-krasota",
    "detail-car": "/experience/cars-rolls-royce-ghost",
    "detail-yacht": "/experience/yachts-azimut-63",
    "travel-hub": "/travel",
    "experiences-hub": "/experiences",
    "flights": "/flights",
    "private-jets": "/private-jets",
    "visas": "/visas",
    "passport-atlas": "/passport-atlas",
    "concierge": "/concierge",
    "membership": "/membership",
    "about": "/about",
    "request": "/request",
    "journal": "/journal",
    "office": "/office",
    "404": "/this-route-does-not-exist",
}

VIEWPORTS: dict[str, dict[str, int]] = {
    "desktop": {"width": 1440, "height": 900},
    "mobile": {"width": 390, "height": 844},
}

# Routes whose non-200 response is the expected result (the error page itself).
EXPECTED_STATUS: dict[str, int] = {"404": 404}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--out", default=str(ROOT / "docs" / "screenshots" / "latest"))
    parser.add_argument("--only", default="", help="Comma separated route names.")
    parser.add_argument("--viewports", default="desktop,mobile")
    parser.add_argument("--full-page", action="store_true", default=True)
    parser.add_argument("--fail-on-error", action="store_true", help="Exit non-zero on console/page errors.")
    args = parser.parse_args()

    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("playwright is not installed. Run: pip install -r requirements-dev.txt", file=sys.stderr)
        return 2

    wanted = [n.strip() for n in args.only.split(",") if n.strip()] or list(ROUTES)
    viewports = [v.strip() for v in args.viewports.split(",") if v.strip()]
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    problems: list[str] = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for vp_name in viewports:
            vp = VIEWPORTS[vp_name]
            context = browser.new_context(viewport=vp, device_scale_factor=1)
            page = context.new_page()
            console_errors: list[str] = []
            page.on("console", lambda m, bucket=console_errors: bucket.append(m.text) if m.type == "error" else None)
            page.on("pageerror", lambda e, bucket=console_errors: bucket.append(str(e)))
            for name in wanted:
                if name not in ROUTES:
                    print(f"[skip] unknown route name {name}")
                    continue
                url = args.base_url.rstrip("/") + ROUTES[name]
                console_errors.clear()
                response = page.goto(url, wait_until="load", timeout=45000)
                page.wait_for_timeout(650)
                page.evaluate("document.querySelectorAll('img[loading=lazy]').forEach(i=>i.loading='eager')")
                # Walk the page so scroll-reveal and lazy content are exercised before capture.
                page.evaluate("""
                  async () => {
                    const step = Math.round(window.innerHeight * 0.8);
                    for (let y = 0; y < document.body.scrollHeight; y += step) {
                      window.scrollTo(0, y);
                      await new Promise(resolve => setTimeout(resolve, 90));
                    }
                    window.scrollTo(0, 0);
                  }
                """)
                page.wait_for_timeout(600)
                status = response.status if response else 0
                target = out_dir / f"{name}-{vp_name}.png"
                page.screenshot(path=str(target), full_page=args.full_page)
                note = ""
                expected = EXPECTED_STATUS.get(name, 200)
                if status != expected:
                    note = f" HTTP {status} (expected {expected})"
                    problems.append(f"{name} {vp_name}: HTTP {status}")
                # The error page itself legitimately requests a missing resource.
                if console_errors and name != "404":
                    note += " console:" + " | ".join(console_errors[:2])
                    problems.append(f"{name} {vp_name}: {console_errors[0][:160]}")
                print(f"[ok] {name:<22} {vp_name:<8} {status}{note}")
            context.close()
        browser.close()

    print(f"\nScreenshots: {out_dir}")
    if problems:
        print(f"Problems detected: {len(problems)}")
        for p in problems:
            print(" -", p)
        if args.fail_on_error:
            return 1
    else:
        print("No HTTP or console errors detected in captured routes.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
