# Architecture audit — The Privilege Office

Audit date: 2026-10-28. Scope: the imported project as received, before the transformation.

## What was received

| Area | Finding |
| --- | --- |
| Runtime | Python + FastAPI + Jinja2 + vanilla JS + SQLite. No Node build step, no React/Next/Astro. |
| Entry point | `app/main.py` (~340 lines) containing routes, security, SQLite access and CSV export in one file. |
| Catalogue | `app/catalog.py` (~152 lines) generating 268 entries from hard-coded name lists. |
| Templates | 16 Jinja templates; `base.html`, `home.html`, `listing.html`, `detail.html` plus hub pages. |
| Assets | `static/` served at `/static`; a separate `public/` media library of 477 files was **never served**. |
| Data | `public/CATALOG_ASSET_INDEX.json` (176 entries), `public/SOURCE_MEDIA_MANIFEST.json` (81 venue paths). |
| Tests | `tests/test_smoke.py` — the suite **could not be collected** against current Starlette. |
| Ops | Dockerfile, compose, CI workflow, Windows/Unix start scripts, `.env.example`. |

## Defects confirmed by inspection and reproduction

1. **Test suite broken at collection.** `Jinja2Templates(directory=..., autoescape=True)` raises
   `TypeError` on current Starlette. Baseline before repair: 0 tests collected.
2. **The `public/` library was unreachable.** Only `/static` was mounted, so all 477 local media files were
   dead weight. Both asset modes resolved to either non-existent `/static/media/...` paths or remote
   `raw.githubusercontent.com` URLs, so the site depended on internet access at runtime.
3. **Every service shared one image.** All 41 cars, all 28 yachts and every other non-venue entry rendered
   the same Unsplash photograph, producing a grid of identical pictures.
4. **No specification data.** Detail pages carried three generic facts; there were no capacity, range,
   duration, inclusion, term or pricing fields to render.
5. **Filters were cosmetic.** The listing exposed only category, destination and a search box. Areas,
   cuisines, vehicle classes and capacity bands did not exist, so the promised specialised discovery
   experiences were impossible.
6. **`scripts/import_source_media.py` did not exist** although `public/README.md` instructed operators to run it.
7. **Rate limiting leaked memory.** `defaultdict(list)` buckets grew without pruning for the process lifetime.
8. **CSRF was absent** on the staff status-update endpoint; the session cookie was `SameSite=strict` only.
9. **No CSRF/origin check, no CSP**, no `Permissions-Policy` beyond a minimal set, and no canonical URLs,
   Open Graph images, structured data or per-route metadata.
10. **The concierge desk did not exist** — only a generic enquiry dialog.
11. **The office dashboard had no detail view, notes, assignment, supplier tracking, filters or metrics.**
12. **`_macros.html` contained a duplicated `onerror` attribute** in `category_card` (dead markup).
13. **`detail.html` had no gallery, no breadcrumb, no structured data and no share action.**
14. **Inconsistent routes**: `/lounges`, `/restaurants`, `/car-rentals`, `/hotels`, `/yachts`, `/jet-skis`
    were published in the sitemap but had no handlers, so they 404'd.

## Decisions taken

* Keep FastAPI + Jinja + vanilla JS + SQLite. No framework migration: the constraints (server-rendered SEO
  pages, enquiry intake, one persistent store) are met, and a rewrite would have added risk without user value.
* Add Playwright and Pillow as **development** dependencies only (browser verification, responsive image
  generation and asset auditing). No front-end bundler: the CSS/JS here is small enough to ship directly, and
  a build step would have to be justified by measurable output gains that a single stylesheet cannot show.
* Serve the local media library at `/media` and enrich the catalogue from the imported source datasets rather
  than inventing specifications.
* Split the monolith into focused modules (`catalog`, `datasets`, `media`, `content`, `concierge`, `store`,
  `security`, `taxonomy`) while keeping `app.main:app` as the importable application object.

## Preserved behaviour

Public routes, enquiry persistence and reference numbers, the enquiry-vs-booking distinction, the staff
dashboard's secret-based access, the browser-only passport photo workspace, the Docker/compose/CI setup and
the imported venue names and image paths all continue to work — now with the local media library actually
served, richer catalogue data, and test coverage that runs.
