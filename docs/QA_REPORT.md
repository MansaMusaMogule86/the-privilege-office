# QA report — The Privilege Office

Evidence gathered on 2026-10-28 in this workspace. Everything below was executed; nothing is inferred.

## 1. Python test suite

```
$ .venv\Scripts\python.exe -m pytest -q
94 passed in 3.45s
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
[PASS] Jet charter form hands off to the request dialog
[PASS] Flight enquiry hands off to the request dialog
[PASS] Visa enquiry hands off to the request dialog
[PASS] Photo workspace previews the image locally — Original image 900 × 1200 px
[PASS] Photo workspace reports resolution checks
[PASS] Photo workspace hides the drop zone after selection
[PASS] Photo workspace can be reset for another image
[PASS] Mobile drawer opens and links are visible
[PASS] Mobile drawer closes
[PASS] No horizontal overflow at 390px — 0px
[PASS] Keyboard shortcut opens search
[PASS] Live search returns results
[PASS] Escape closes the search overlay
[PASS] Photo workspace states it stays in the browser
[PASS] Office desk is protected from anonymous visitors
[PASS] Office desk shows the sign-in form
[PASS] Wrong access key is rejected — Invalid access key.
[PASS] Access key never appears in the URL
[PASS] Valid access key opens the desk
[PASS] Queue shows the submitted enquiries
[PASS] Request detail opens
[PASS] Detail shows structured concierge fields or a plain request
[PASS] Status and assignment persist
[PASS] Internal note is stored
[PASS] Activity history is recorded
[PASS] No console errors during the journeys
[PASS] No failed network requests

38/38 journeys passed
```

The staff journeys run against a server started with a throwaway `TPO_ADMIN_KEY` (never a deployed
secret) and a temporary SQLite file, so the whole desk workflow — sign in, reject a bad key, open a
request, change status, assign an advisor, add a note, read the activity history — is exercised in a
real browser.

## 2b. Site-wide crawls

```
$ .venv\Scripts\python.exe scripts\verify_links.py
pages checked: 661
assets checked: 458
link problems: 0

$ .venv\Scripts\python.exe scripts\audit_accessibility.py
routes audited: 31
accessibility problems: 0

$ .venv\Scripts\python.exe scripts\stress_api.py --workers 20
concurrent submissions: 20, accepted: 20, unique references: 20
rows stored in the queue file: 20
throttling pass: accepted 5, throttled 5
stress problems: 0
```

`verify_links.py` walks every public route, every catalogue detail page, every internal `href`, `src`,
`srcset` entry and form action, and checks edge-case query strings (`?page=999`, `?page=abc`,
`?seats=abc`, `<script>` payloads, path traversal in sort keys). It also flags duplicate element ids,
which is the check that keeps the hand-written macros honest.

`audit_accessibility.py` is a heuristic sweep per route: images without `alt`, controls without a
label (implicit or explicit), duplicate attributes on one element, `aria-hidden` containers that still
hold focusable controls, heading order, `lang`, viewport, duplicate titles, and JSON-LD validity.

`stress_api.py` proves the single-file queue survives simultaneous writes and that abuse protection
throttles politely (429 with a human message, nothing written) instead of failing.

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

### Defects found by the second verification pass

| Defect | How it surfaced | Fix |
| --- | --- | --- |
| Passport photo workspace always reported "That image could not be opened." | New journey that uploads a real file; the preview silently failed | My own CSP had no `blob:` in `img-src`, so the client-side `URL.createObjectURL` preview was blocked. `blob:` added and asserted by `test_security_headers_are_present` |
| Staff sign-in form could not work at all | New office journey: nothing happened on submit | `office.js` was only loaded when already signed in, so the form fell back to a native GET submit — the access key would have travelled in the URL. Script now loads on the sign-in view, the form posts to a new `/office/login` route that verifies server-side, and the journey asserts the key never appears in the URL |
| "Corporate concierge" mega-menu link pointed at a non-existent collection | `verify_links.py` crawl (661 pages) | Corrected to the real detail URL |
| Header mega panel used an `<h2>` before the page `<h1>` | `audit_accessibility.py` heading-order check | Converted to a styled `<p>`; listing, journal, destination and membership pages gained the missing heading level |
| Closed overlays kept focusable controls in the tab order if CSS failed | `audit_accessibility.py` `aria-hidden` check | Overlays ship with `inert` and the toggle sets it; non-active gallery frames are `hidden` instead of only styled |
| Rate limits were hard-coded | `stress_api.py`: a 20-request burst from one address returned 12 × 429 | Limits are now environment-driven (`TPO_LIMIT_ENQUIRY`, `TPO_LIMIT_OFFICE_LOGIN`, `TPO_LIMIT_PARSE`, `TPO_LIMIT_WINDOW_SECONDS`) so a shared office or hotel network can be accommodated without a code change; the throttling path itself is asserted |
| Reference column could have collided under concurrency | `stress_api.py` compared references and stored rows | Verified: 20 parallel submissions produced 20 unique references and 20 stored rows |

### Editor diagnostics on the Jinja templates

The counters VS Code shows next to `templates/*.html` are the built-in HTML validator reading template
source as finished HTML; every `{{ ... }}` inside a tag is reported. This is an editor artefact, not a
defect — proven by `scripts/template_syntax_report.py` (207 Jinja constructs, **0 unbalanced tags**),
`scripts/audit_accessibility.py` (31 rendered routes, 0 findings, including element balance) and
`tests/test_markup_integrity.py`. `.vscode/settings.json` and `.vscode/extensions.json` are committed to
remove the false errors. See `docs/EDITOR_SETUP.md`.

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
$ .venv\Scripts\python.exe -m ruff check .
All checks passed!
```

Ruff is configured in `pyproject.toml` (pycodestyle, pyflakes, isort, pyupgrade, bugbear, bandit rules; 120-column
line length). Every reported finding was fixed or explicitly annotated with its justification — for example the
three string-built SQL statements (column names come from a fixed allowlist), the MD5 duplicate detector in the
asset audit (never used for security) and the intentional `0.0.0.0` bind used by the container image.

Robustness was measured rather than assumed:

* 20 simultaneous enquiry submissions produced 20 unique references and 20 rows in the SQLite queue — no
  `database is locked` errors, because writes go through a single short-lived connection per request with WAL
  and a busy timeout.
* 11 malformed or abusive payloads (missing consent, invalid address, 6 kB message, unknown category, honeypot
  filled, broken JSON, wrong content type, oversized brief, anonymous status change, POST to a read endpoint,
  unknown facet slug) were all rejected with 4xx and no 5xx anywhere in 376 logged requests.
* Abuse protection throttles politely: with `TPO_LIMIT_ENQUIRY=5`, ten rapid submissions returned exactly five
  `200` and five `429`, and none of the throttled requests were stored.
* The limiter is configurable (`TPO_LIMIT_ENQUIRY`, `TPO_LIMIT_OFFICE_LOGIN`, `TPO_LIMIT_PARSE`,
  `TPO_LIMIT_WINDOW_SECONDS`) because shared office and hotel networks place many legitimate guests behind one
  address.

Graceful degradation was also verified: with `public/datasets/` and `public/images/source/` temporarily removed, the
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


## 8. Marketplace phase 1 verification (2026-11-10)

Run in a clean workspace against commit `HEAD` of this phase. Real images were replaced by empty placeholders in
that workspace, so visual checks cover layout and contrast, not photography.

| Check | Result |
| --- | --- |
| `pytest -q` | **149 passed** (102 at baseline; +registry, taxonomy, indexing, redirects, status lookup, proxy trust, Travelpayouts adapter) |
| `ruff check .` | clean |
| `scripts/verify_links.py` | 2,371 pages, 458 assets, **0 problems** |
| `scripts/audit_accessibility.py` | 40 routes, **0 problems** |
| `scripts/template_syntax_report.py` | 0 unbalanced templates |
| `scripts/seo_audit.py` | 464 URLs, 216 indexable = 216 in sitemap, **0 errors, 0 warnings**, 45 length notices |
| `scripts/stress_api.py` | 20/20 concurrent writes stored; throttling 5×200 then 5×429; **0 problems** |
| `scripts/verify_journeys.py` | **37/38**. The one failure is `fonts.googleapis.com` unreachable from the sandbox (no internet); confirmed by logging failed requests — the only failing host. Expected to pass in CI. |
| PostgreSQL 16 | `0001_core.sql` + `0002_seed_registry.sql` apply cleanly (30 tables, 177 destinations, 145 categories); overlapping hold rejected by exclusion constraint; supplier-less publish rejected by check constraint |
| Responsive | Destination pages at 1280 px and 390 px: no horizontal overflow, no console errors |

Defects found and fixed in this phase are listed in `AUDIT_REPORT.md §2`.

### Not verified

* Travelpayouts live mode — no credentials supplied.
* Safari, Firefox, screen readers — manual pass outstanding.
* Core Web Vitals field data — no deployment.


## 9. Global destination expansion verification (2026-11-10)

| Check | Result |
| --- | --- |
| `pytest -q` | **190 passed** (+ status system, 30 priority destination URLs, merged emirate pages, legacy redirects, category landings, 22 previews, honest preview content, waitlist JSON + form, office launch/rollback, invalid settings, add destination, waitlist export, slug collisions) |
| `ruff check .` | clean |
| `scripts/verify_links.py` | 2,588 pages, 458 assets, **0 problems** |
| `scripts/audit_accessibility.py` | 46 routes, **0 problems** |
| `scripts/seo_audit.py` | 595 URLs, 218 indexable = 218 in sitemap index, **0 errors, 0 warnings** |
| `scripts/stress_api.py` | **0 problems** |
| `scripts/verify_journeys.py` | 37/38 — the single failure is Google Fonts being unreachable from the sandbox (only failing host) |
| PostgreSQL 16 | 31 tables; seed loads 211 destinations (3 live markets, 22 coming soon, 12 planned); double-booking and supplier-less publish both rejected |
| Responsive | Home, directory, preview, city, landing, Stays at 1440/1280/390 px: no horizontal overflow, no console errors |
