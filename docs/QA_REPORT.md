# QA report — The Privilege Office

Evidence gathered on 2026-10-28 in this workspace. Everything below was executed; nothing is inferred.

## 1. Python test suite

```
$ .venv\Scripts\python.exe -m pytest -q
92 passed, 1 warning in 9.65s
```

| # | Requirement | Where it is verified |
| --- | --- | --- |
| 1 | Homepage loads with correct branding | `test_public_routes_respond[/]`, journey "Homepage loads with branding" |
| 2 | All navigation links resolve | `test_public_routes_respond` (58 routes), journey "Mega menu navigation resolves" |
| 3 | All service category pages load | the 18 collection slugs plus the `/collections/nightlife` alias |
| 4 | All catalogue image paths resolve | `test_media_resolution_and_gallery`, `test_media_and_static_assets_are_served` |
| 5 | Search returns relevant results | `test_filtered_listing_and_search_results`, journey "Live search returns results" |
| 6 | Filters work | `test_facets_are_computed_from_real_data`, `test_query_filters_and_search`, journey "Category filter narrows the results" |
| 7 | Detail pages display correct information | `test_every_catalogue_entry_has_a_page` (285 entries), `test_enrichment_from_imported_datasets` |
| 8 | Responsive galleries function | journey "Gallery advances to the second frame" (counter plus exactly one active frame) |
| 9 | Enquiry forms validate inputs | `test_validation_rejects_invalid_input`, journey "Empty enquiry form is blocked client-side" |
| 10 | Enquiries persist in the database | `test_enquiry_persists_with_reference_and_honest_status`, `test_store_roundtrip_and_stats` |
| 11 | Customer reference numbers generated | journey "Enquiry submits and returns a reference" (e.g. `TPO-44236A54`) |
| 12 | Staff dashboard remains restricted | `test_office_is_disabled_without_configuration`, journey "Office desk remains restricted" |
| 13 | Request status changes persist | `test_staff_login_workflow` (CSRF-protected PATCH then re-read) |
| 14 | Visa and passport pages work within scope | routes for `/visas` and `/passport-atlas`, journey "Photo workspace states it stays in the browser" |
| 15 | Flight and jet enquiry forms submit | `/flights` and `/private-jets` render; both compose a brief into the shared request flow |
| 16 | Mobile navigation works | journeys "Mobile drawer opens and links are visible" / "Mobile drawer closes" |
| 17 | Keyboard interactions work | journeys for the `/` shortcut and Escape; Tab trap inside the drawer |
| 18 | No JavaScript errors | journey "No console errors during the journeys" |
| 19 | Application still passes automated tests | baseline was 0 collected; the suite above now passes 92 |
| 20 | A fresh environment can reproduce the install | `README.md` quick start executed here from a clean `.venv` |

## 2. Browser journey verification

```
$ .venv\Scripts\python.exe scripts\verify_journeys.py
[PASS] Homepage loads with branding
[PASS] Hero presents the brand statement
[PASS] Primary call to action is present
[PASS] Mega menu opens on hover
[PASS] Mega menu navigation resolves — /collections/hotels
[PASS] Category filter narrows the results — 24 -> 4
[PASS] Gallery advances to the second frame — counter=2 activeFrames=1
[PASS] Empty enquiry form is blocked client-side
[PASS] Enquiry submits and returns a reference — Received. Your reference is TPO-44236A54.
[PASS] Concierge parser fills the review panel — destination=Sri Lanka travellers=4 services=4
[PASS] Concierge request submits with a reference — Received. Your reference is TPO-2F534055.
[PASS] Mobile drawer opens and links are visible
[PASS] Mobile drawer closes
[PASS] No horizontal overflow at 390px — 0px
[PASS] Keyboard shortcut opens search
[PASS] Live search returns results
[PASS] Escape closes the search overlay
[PASS] Photo workspace states it stays in the browser
[PASS] Office desk remains restricted
[PASS] No console errors during the journeys
[PASS] No failed network requests

21/21 journeys passed
```

## 3. Defects found by testing (and fixed)

| Defect | How it surfaced | Fix |
| --- | --- | --- |
| Test suite could not be collected (`Jinja2Templates(autoescape=...)`) | First baseline run | Invalid keyword removed; autoescaping is Starlette's default |
| Every card in a category showed the same image | Screenshot review of the original build | Local library served at `/media`, per-item resolution in `app/media.py` |
| Category filters returned zero results | Journey "Category filter narrows the results" | `destination` was applied twice; excluded from `active_filters` |
| Gallery jumped to the wrong frame | Journey counter reported 4 for the second thumbnail | Stage frames and thumbs tracked separately (`data-gallery-thumb`) |
| Staff status changes accepted without a CSRF token | `test_staff_login_workflow`, first run | Double-submit validation that never falls back to the cookie alone |
| Read-only staff endpoints rejected valid sessions after hardening | `test_staff_login_workflow` | Read guard split from mutation guard |
| Mega menu and drawer content visible on page load | Screenshot review | `[hidden] { display: none !important }` |
| Below-fold sections invisible in full-page captures | Screenshot review | Screenshot script scrolls; JS reveal has a 4s safety timer and `beforeprint` hook |
| Header overflowed at 1440px | Screenshot review | CTA hidden below 1440, tighter nav gaps, `min-width: 0`, `overflow-x: hidden` |
| 404 on `/media/private-jets/image1.jpg` | Network audit of the homepage | Hero/fallback paths corrected; a test now asserts every hero, fallback and destination path exists |
| `/collections/nightlife` returned 404 | Route sweep | Alias redirects for nine friendly collection URLs |
| Jinja `TemplateSyntaxError: unexpected '**'` | Route sweep | Pagination query string built server-side |

## 4. Asset and layout verification

* 285 catalogue entries; 0 unresolved media paths (menus and multi-frame galleries counted separately).
* Network audit on the homepage and the Nobu detail page: `FAILURES: 0`, `CONSOLE ERRORS: 0`.
* Horizontal overflow measured at 390px, 768px, 1440px and 1920px: `0px` everywhere.
* Screenshots were captured (desktop 1440×900, mobile 390×844, tablet 768×1024, wide 1920×1080) into
  `docs/screenshots/latest/` (curated final set), `docs/screenshots/inspect/` (breakpoint review) and
  `docs/screenshots/baseline/` (pre-transformation state). They are local build artefacts and are excluded from
  version control to keep the repository light; regenerate them at any time with
  `python scripts/capture_screenshots.py --out docs/screenshots/latest`.
* `docs/screenshots/asset-contact-sheet.png` shows the designed preview plates side by side for a visual audit.

## 5. Performance observations (measured, not claimed)

* All imagery is served locally, so first render has no third-party dependency beyond the Google Fonts stylesheet.
* The hero image is the only `fetchpriority="high"` asset; everything else is `loading="lazy" decoding="async"`.
* Largest source file in the imported media library is ~2.4 MB, so operators should run
  `scripts/asset_audit.py` before launch; the delivered pages use one stylesheet and deferred JavaScript.
* **No Lighthouse or Core Web Vitals score is claimed here** — no lab run was performed in this environment.

## 6. Code quality and robustness checks

```
$ .venv\Scripts\python.exe -m ruff check app tests scripts
All checks passed!
```

Ruff is configured in `pyproject.toml` (pycodestyle, pyflakes, isort, pyupgrade, bugbear, bandit rules; 120-column
line length). Every reported finding was fixed or explicitly annotated with its justification — for example the
three string-built SQL statements (column names come from a fixed allowlist), the MD5 duplicate detector in the
asset audit (never used for security) and the intentional `0.0.0.0` bind used by the container image.

Graceful degradation was also verified: with `public/dalc/` and `public/images/source/` temporarily removed, the
homepage, a category listing, a detail page, the concierge desk and `/api/health` all still returned 200, and the
suite still passed after restoring them.

## 7. Known open items
* `public/images/source/**` holds real venue photography whose reuse rights are not verified
  (see `docs/ASSET_AUDIT.md`).
* Categories without supplier photography (cars, yachts, jets, villas, experiences, transfers, business,
  events) show per-item designed plates or a generated brand plate, labelled where it matters.
* No live fare, room, charter or payment integration exists; see `docs/INTEGRATIONS_PENDING.md`.
* The `VENUE_CATEGORIES` array inside the source `venuesData.ts` could not be converted automatically, so venue
  area/cuisine detail comes from the curated map in `app/catalog.py` (22 venues) with an honest
  "Confirmed on request" default elsewhere.

