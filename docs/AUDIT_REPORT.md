# Audit report — verified architecture and gap analysis

Audit date: 2026-11-10. Baseline commit before this phase: `6e7dada` (user repository), re-verified in a
clean workspace. Everything below was observed by running the code, not inferred from documentation.

## 1. Verified architecture

| Area | Observed | Evidence |
| --- | --- | --- |
| Runtime | Python 3.11+, FastAPI 0.162, Starlette 1.10, Jinja2, vanilla JS, one CSS file. No Node, no `package.json`, no build step. | `requirements.txt`, `app/main.py`, `static/` |
| Rendering | Server-rendered Jinja templates; progressive JS for search overlay, dialogs, forms, filters. | `templates/*.html`, `static/js/app.js` |
| Data | Catalogue is Python code + JSON datasets (285 entries, 18 categories). SQLite holds enquiries, notes and activity only. | `app/catalog.py`, `public/datasets/`, `app/store.py` |
| Booking | None. Enquiry → review → quotation → confirmation is a *manual* status on an enquiry row. | `store.STATUSES` |
| Auth | One shared office key → HMAC-signed session cookie + CSRF. No customer or supplier accounts. | `app/security.py`, `/office` |
| Integrations | None connected. Env placeholders for Travelpayouts, hotel, aviation, payments. | `.env.example`, `docs/INTEGRATIONS_PENDING.md` |
| SEO | Canonicals, OG, JSON-LD, robots.txt, dynamic sitemap. English only. | `templates/base.html`, `app/main.py` |
| Tests/CI | 102 pytest cases at baseline (149 now), Ruff, link crawl, a11y sweep, Playwright journeys in CI. | `tests/`, `.github/workflows/ci.yml` |
| Git | 5 commits, clean tree, single branch. | `git log` |

## 2. Defects found and fixed in this phase

| Sev | Defect | Evidence | Fix |
| --- | --- | --- | --- |
| **Critical** | Mojibake on every page (`â†—`, `Â·`, `CÃ‰ LA VI`, broken en dashes in yacht filters). 12 files had been double-encoded on save. | Rendered HTML of `/`, `/visas`, `/collections/yachts` | Files re-decoded; BOMs removed; test guards it |
| **High** | `<built-in method copy of dict object>` printed instead of copy on home, about, membership, Dubai and concierge pages (Jinja `x.copy` resolves to `dict.copy`). | `templates/home.html:297` etc. | `x["copy"]`; regression test |
| **High** | Rate limits bypassable: `X-Forwarded-For` trusted unconditionally, so each request could claim a new IP (office login brute-force limit included). | `app/security.py:client_ip` | Trusted only with `TPO_TRUST_PROXY=true`, right-most hop; unit test |
| **Medium** | Misleading structured data: every reference entry emitted `Service` with The Privilege Office as *provider* of e.g. a restaurant, plus an `Offer` with `PreOrder` availability. | `/experience/*` JSON-LD | Removed; breadcrumb only |
| **Medium** | Filtered, sorted and internal-search URLs indexable (duplicate/empty combinations). | `/explore?…`, `/search` | `noindex, follow` for any query string, `/search`, `/request-status`, `/office` |
| **Medium** | 90+ detail pages with identical templated descriptions were in the sitemap (thin content). | `scripts/seo_audit.py` | Indexed only when description is unique and the entry is in-market |
| Low | `GET /office/login` → 405; `/contact` was a redirect, not a page; footer "Partnership enquiries" pointed at the generic form. | server log | Redirect added; real pages built |

## 3. Gap analysis against the marketplace brief

Severity = impact on the brief's goal × distance from done. "Blocked" means an owner decision, credential or
contract is required before engineering can finish it.

| # | Sev | Gap | Evidence (before) | Status after this phase |
| --- | --- | --- | --- | --- |
| G1 | Critical | **No verified supply at all.** 285 entries, 0 `verified`; 52 marked "unverified supply". A marketplace cannot sell what it has not contracted. | `catalog.Item.verified` all False | Unchanged by design. Coverage matrix makes it visible. Blocked on supplier signing (business). |
| G2 | Critical | **No booking engine, inventory, holds or payments.** | no tables beyond enquiries | Schema designed and proven on PostgreSQL 16 (exclusion constraint rejects double booking). Not wired: needs D1, D3. |
| G3 | Critical | **Geography limited to 3 hand-written pages**; Dubai modelled as a country. | `content.DESTINATIONS`, `item.country == "Dubai"` | **Done:** registry of 177 nodes — 7 emirates, 12 regions, 9 provinces, 25 districts, 79 cities, 26 areas, 16 zones; data-driven routes. |
| G4 | High | **Taxonomy flat (18 categories), not extensible.** | `app/taxonomy.py` | **Done:** 16 groups / 145 categories, stable IDs, aliases, country eligibility, safety/licensing flags, legacy mapping. |
| G5 | High | No accommodation marketplace (owner dashboards, calendars, iCal, rates, deposits, registration numbers). | — | Schema only (`properties`, `rate_plans`, `inventory_claims`, `calendar_sync`). Phase 4. |
| G6 | High | No customer, supplier or role-based accounts; one shared admin key. | `security.admin_configured` | Schema (`users`, `memberships`, RBAC enum, supplier isolation). Phase 6. |
| G7 | High | No localisation; `lang="en"` only; no hreflang. | `base.html` | Architecture planned (`INTERNATIONAL_SEO_PLAN.md`); translations stored as drafts, not published. |
| G8 | High | Travelpayouts not integrated; docs assumed hotels via Travelpayouts. | `.env.example` | **Adapter built (mock default)** for Data API, partner links, statistics. Hotellook closed 2025-10-20 — hotel data is not available via Travelpayouts. Live untested (no credentials). |
| G9 | Medium | Out-of-market inventory: 15 hotels in Paris, London, Venice, Tokyo, Hong Kong, Singapore, Maldives. | catalogue | Flagged, kept, excluded from sitemap. Decision D6. |
| G10 | Medium | Catalogue data quality: jets carry marketing copy in `location`; Sri Lanka/Morocco entries had no city. | `jets-*` items | 24 of 37 SL/MA entries now auto-placed at city/zone level; jet `location` fix is Phase 3. |
| G11 | Medium | No admin BI (GBV, funnels, supplier response times, CWV). | `/office` | Coverage matrix generated; dashboards need real data sources (Phase 6–7). |
| G12 | Medium | Media rights unverified for imported venue photography. | `docs/ASSET_AUDIT.md` | Unchanged. Blocked on rights clearance. |
| G13 | Medium | Rate limiter in-process only; SQLite single-writer. | `security._buckets` | Acceptable for one instance; Redis/Postgres needed before scale-out (D1). |
| G14 | Low | No Core Web Vitals field data. | — | Needs a deployed origin + RUM or CrUX. Lab checks only. |

## 4. What was preserved

All existing routes (now 200 or permanent redirect), the enquiry API and reference numbers, office desk,
concierge parser, passport photo workspace, brand assets, design tokens, Docker/CI and the 285 catalogue
entries. The only URL that moved is `/destinations/dubai` → `/destinations/uae/dubai` (301).

## 5. Decisions requiring owner approval

See `IMPLEMENTATION_ROADMAP.md §Decisions` — D1 Postgres, D2 payment gateway, D3 merchant-of-record model,
D4 first supplier cohort, D5 language launch order, D6 out-of-market inventory, D7 southern Moroccan regions (resolved: live),
D8 deployment target.

## 6. Second audit — global destination expansion brief (2026-11-10)

| Brief item | Existed before this round | Added | Still missing |
| --- | --- | --- | --- |
| Three-level destination status | Hierarchy only; everything implicitly live | `live` / `coming_soon` / `planned`, inherited, office-configurable | — |
| All 7 Emirates, 12 regions, 9 provinces with pages | Yes (3-segment URLs) | Short `/destinations/{country}/{place}` URLs; one page per emirate (city merged); 301s | Reviewed editorial per city |
| Priority cities (Marrakech … Dakhla; Colombo … Arugam Bay) | All present | Test asserts each URL | Photography, guides |
| 22 coming-soon previews + waitlist | None | All 22, honest content, consented waitlist | Licensed photography |
| Shared taxonomy, empty states | Yes | Category landings; brief's 24 categories mapped (`DESTINATION_ARCHITECTURE.md`) | — |
| Rental marketplace | Schema only | Architecture document | Implementation (needs D1–D3) |
| Travelpayouts + suppliers | Adapter (mock) | — | Credentials; brand approvals |
| Navigation Home…Contact | Different nav | New nav, Stays and Transport hubs | — |
| Explore Destinations: Live vs Coming soon | Single list | Split directory with regions and continents | — |
| SEO: sitemap index, Search Console readiness | Single sitemap | Sitemap index; verification meta via env | hreflang (needs reviewed translations), CWV field data |
| Admin destination management | None | Status, SEO, intro, image, add destination, waitlist, audit | Suppliers, bookings, revenue, languages, uploads |
| Business gap analysis | — | `BUSINESS_GAP_ANALYSIS.md` (impact/effort/risk/evidence) | Market data to test hypotheses |

Preserved: every existing page, collection, enquiry flow and office feature. Dining & Nightlife, Visas & Passports
and Business Services left the top bar but remain pages linked from mega menus, footer and mobile menu.
