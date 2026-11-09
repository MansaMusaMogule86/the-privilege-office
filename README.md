# THE PRIVILEGE OFFICE

A private office for travel, dining, experiences, mobility and business services — delivered as a runnable
FastAPI + Jinja website with working service discovery, real enquiry intake, a client-facing concierge desk and
a restricted staff dashboard.

This is **not** an instant-booking agency. Every price, date and availability shown is reference information
until a human confirms it with the supplier in writing. That distinction is enforced in the code: the catalogue
never claims availability, the office desk tracks enquiry → review → quotation → confirmation → closed as
separate states, and no payment is collected anywhere on the site.

## Quick start

Requires Python 3.11 or newer.

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS / Linux: source .venv/bin/activate

pip install -r requirements.txt
python -m app.main
```

Open **http://localhost:8000**. The SQLite database is created automatically at `data/privilege.sqlite3`.

Windows one-liner: `start-windows.bat`. macOS/Linux: `./start-unix.sh`.

### With development tooling

```bash
pip install -r requirements-dev.txt
python -m playwright install chromium     # browser verification
pytest -q                                 # 190 tests
python scripts/verify_journeys.py          # 38 browser journeys
python scripts/verify_links.py             # crawl 661 pages, 458 assets, edge-case URLs
python scripts/audit_accessibility.py      # heading order, labels, alt text, markup balance
python scripts/template_syntax_report.py   # Jinja-in-HTML report; fails on unbalanced tags
python scripts/stress_api.py               # 20 concurrent writes + malformed payloads
python scripts/asset_audit.py              # media inventory -> docs/ASSET_AUDIT.md
python scripts/seo_audit.py                # technical SEO gate (fails on errors)
python scripts/registry_report.py          # regenerate coverage matrix + taxonomy docs
python scripts/export_registry_sql.py      # regenerate the Postgres registry seed
```

Optional data and media imports (the site runs without them):

```bash
python scripts/import_reference_data.py          # optional: reference datasets -> public/datasets/
python scripts/import_source_media.py --github   # optional: source photography -> public/images/source/
python scripts/generate_editorial_plates.py      # brand plates where no photography exists
```

## Private office dashboard

```text
TPO_ADMIN_KEY=<long unique value>
TPO_SESSION_SECRET=<long random value>
TPO_SECURE_COOKIES=true          # only when served over HTTPS
```

Open **http://localhost:8000/office**. Without both secrets the dashboard stays disabled and says so. The access
key is compared server-side only: the browser receives an HMAC-signed, HTTP-only session cookie, and every
mutation requires a CSRF token supplied with the request. No credentials exist in this repository.

## What is inside

* **285 catalogue entries across 18 categories** — venues, hotels, villas, cars, chauffeurs, yachts, private
  aviation, flights, water, desert, sky, wellness, culture, events and business services.
* **81 venue records** carried over from the imported source lists, with their original directory paths
  preserved so real photography can be imported without touching the catalogue.
* **Enriched specifications** from imported source datasets: aircraft class, capacity and range; yacht length and
  guest capacity; vehicle class, seats and fuel with indicative day rates; activity durations and prices.
* **Category-specific discovery**: facets computed from the catalogue itself (area, cuisine, vehicle class,
  brand, seats, transmission, length, guests, charter length, aircraft class, range, passengers, duration, time
  of day) plus search, sorting and pagination.
* **Premium detail pages**: hero imagery, multi-frame galleries where photography exists, specification tables,
  inclusions, terms, indicative pricing with an explicit note, related entries, map link, share and an enquiry panel.
* **Concierge desk**: describe a requirement in ordinary language — "a private villa in Sri Lanka, flights from
  Dubai for four people, transfers and a yacht for Saturday" — and a deterministic parser extracts destination,
  dates, travellers, services, budget, preferences and requirements for you to review before submitting. No AI
  provider is called unless one is configured.
* **Real enquiry intake**: consent required, honeypot, server-side validation, origin checks, rate limiting,
  SQLite persistence and an immediate `TPO-…` reference number.
* **Restricted office desk**: statistics computed from stored rows, filters, request detail, status, priority,
  assignment, supplier and budget fields, internal notes, activity history and CSV export.
* **Global mobility**: guided visa enquiry, document checklists, application-status vocabulary and a
  browser-only photo workspace. No rule engines, no approval probabilities, no identity-image editing.
* **SEO and metadata**: canonical URLs, Open Graph, Twitter cards, JSON-LD (Organization, Service, Article,
  BreadcrumbList), robots and a dynamic sitemap.
* **Security**: CSRF double-submit, origin checks, a pruning rate limiter, HMAC sessions, CSP and hardened
  headers, no card data collected, passport photographs never uploaded.

## Project layout

```text
app/
  main.py       routes, SEO context, public API
  catalog.py    the catalogue (285 entries, enriched)
  reference_data.py       imported reference datasets
  media.py      media resolution, galleries, menus
  taxonomy.py   categories, worlds, filters, sorts
  content.py    destinations, membership, trust, FAQ, journal, mobility, legal
  concierge.py  deterministic request parsing
  store.py      SQLite schema, notes, activity, statistics, export
  security.py   sessions, CSRF, origin checks, rate limiting, headers
templates/      Jinja templates (base, home, listing, detail, hubs, desks)
static/         design system CSS, vanilla JS, brand assets and generated plates
public/         local media library (served at /media), datasets (public/datasets), provenance manifests
scripts/        importers, asset audit, plate generator, screenshots, journey verification
tests/          pytest suites (units + routes)
docs/           audit, design system, asset audit, QA report, integrations, implementation report
```

## Honest gates before going live

Not connected, and not pretended to be: live flight fares (Travelpayouts or equivalent), hotel or villa
availability, charter operator inventory, payments, licensed visa rules or government submissions, outbound
email, analytics and maps. Each is documented with its requirements in `docs/INTEGRATIONS_PENDING.md`.

Also required before commercial launch: supplier agreements and licences, verified media rights (see
`docs/ASSET_AUDIT.md`), legal review of the privacy notice and terms templates, a managed database with
encrypted backups, monitoring, and the `docs/GO_LIVE_CHECKLIST.md` gates.

## Docker

```bash
cp .env.example .env      # then set unique administrative secrets
docker compose up --build
```

The compose file mounts a persistent volume for SQLite. Keep secure backups and never place the database in a
publicly served directory.

## Test

```bash
pytest -q
python scripts/verify_journeys.py      # 38 browser journeys, incl. the staff desk workflow
python scripts/verify_links.py         # every route, link, asset and form action
python scripts/audit_accessibility.py  # per-route accessibility, markup balance, JSON-LD
python scripts/template_syntax_report.py  # Jinja-in-HTML report, fails on unbalanced markup
python scripts/stress_api.py           # concurrent writes, malformed payloads, throttling
```

CI runs all of the above on every push: `pytest`, Ruff, the crawl, the accessibility sweep, the template
report, the stress run, the browser journeys and a console-error screenshot pass.

## Editor setup

`templates/*.html` are Jinja templates, so an editor that parses them as plain HTML reports every
`{{ ... }}` inside a tag as an error. `.vscode/settings.json` and `.vscode/extensions.json` are committed
with the Jinja language association and the validator settings that remove those false errors, and
`scripts/template_syntax_report.py` + `scripts/audit_accessibility.py` prove the markup itself is sound
(207 Jinja-in-HTML constructs, 0 unbalanced tags, 31 routes clean). See `docs/EDITOR_SETUP.md`.

## Documentation

| Document | Contents |
| --- | --- |
| `docs/IMPLEMENTATION_AUDIT.md` | What was received, what was broken, what was decided |
| `docs/DESIGN_SYSTEM.md` | Tokens, typography, components, motion, responsive and accessibility rules |
| `docs/ASSET_AUDIT.md` | Media inventory, duplicates, resolution, rights status |
| `docs/QA_REPORT.md` | Test evidence, defects found and fixed, open items |
| `docs/IMPLEMENTATION_REPORT.md` | Full change log and deployment readiness |
| `docs/EDITOR_SETUP.md` | Why VS Code shows errors on Jinja templates and how it is configured |
| `docs/INTEGRATIONS_PENDING.md` | Every integration that still needs credentials or approval |
| `docs/BUILD_SCOPE.md`, `docs/CATALOG_PROVENANCE.md`, `docs/GO_LIVE_CHECKLIST.md` | Original scope, provenance and launch gates |
| `docs/AUDIT_REPORT.md`, `docs/IMPLEMENTATION_ROADMAP.md` | Marketplace gap analysis, phases and owner decisions (start here) |
| `docs/DESTINATION_COVERAGE_MATRIX.md`, `docs/ACTIVITY_TAXONOMY.md` | Generated from `app/registry/` by `scripts/registry_report.py` |
| `docs/DATABASE_SCHEMA.md`, `migrations/postgres/` | Marketplace schema (verified on PostgreSQL 16, not yet applied) |
| `docs/TRAVELPAYOUTS_INTEGRATION.md`, `docs/SUPPLIER_INTEGRATIONS.md` | What each provider really offers; adapter in `app/integrations/` |
| `docs/BOOKING_AND_PAYMENT_ARCHITECTURE.md`, `docs/SECURITY_AND_COMPLIANCE.md` | Booking states, payments, ledger, threat model, legal questions |
| `docs/SEO_TECHNICAL_AUDIT.md`, `docs/SEO_KEYWORD_MAP.md`, `docs/INTERNATIONAL_SEO_PLAN.md`, `docs/COMPETITOR_GAP_ANALYSIS.md` | Search |
| `docs/PRODUCT_REQUIREMENTS.md`, `docs/DEPLOYMENT_READINESS.md` | Requirements and launch gates |
| `docs/DESTINATION_ARCHITECTURE.md`, `docs/COMING_SOON_SYSTEM.md` | Status system, URL scheme, launching destinations without code |
| `docs/ACCOMMODATION_MARKETPLACE.md`, `docs/ADMIN_DASHBOARD.md` | Rental marketplace design and office desk capabilities |
| `docs/BUSINESS_GAP_ANALYSIS.md`, `docs/CHANGELOG.md` | Ranked commercial gaps; implementation changelog |

