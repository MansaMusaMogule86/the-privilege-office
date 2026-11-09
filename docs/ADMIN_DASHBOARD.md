# Admin dashboard architecture

The office desk (`/office`) is protected by the server-side access key → HMAC session + CSRF on every mutation.
Per-user accounts with roles (`concierge`, `finance`, `admin`, supplier roles) are designed in `0001_core.sql` and
replace the shared key in Phase 6.

## Built

| Section | Route | Capabilities |
| --- | --- | --- |
| Requests | `/office` | Queue, filters, detail, status/priority/assignment/supplier/budget, internal notes, activity history, CSV export |
| Destinations | `/office/destinations` | Every country/region/city/zone with status, indexability, reference-entry count and waitlist count; filter by status; per destination: status (live/coming soon/planned/inherit), content review, SEO title and description, approved introduction, hero image (local paths only); **add new destinations** (country, region, city, zone, area); audit trail |
| Waitlist | `/office/waitlist` | Registrations by destination, counts, CSV export |
| SEO summary | `/office/destinations` stats | Indexable pages, live-but-noindex pages, indexable pages without an SEO description |

All writes: session + origin + CSRF; validated by the registry; rolled back on validation failure; logged to
`admin_audit` (before/after JSON).

## Brief requirements and status

| Requirement | Status |
| --- | --- |
| Add countries, cities, areas | ✅ |
| Set Planned / Coming soon / Live | ✅ |
| Control destination SEO metadata | ✅ |
| Manage waitlist registrations | ✅ |
| Review technical SEO issues | 🟡 summary in the desk; full crawl is `scripts/seo_audit.py` in CI |
| Manage bookings and concierge requests | 🟡 requests ✅; bookings need the booking engine |
| Upload destination images | 🟡 path field only; uploads need object storage and a rights record (decision D8) |
| Add activities and service categories | 🟡 via `taxonomy.json` (versioned, reviewed); an office editor is next |
| Manage supplier listings / approve accommodation | ⬜ schema ready (`suppliers`, `supplier_documents`, `listings.status`) |
| Configure supported languages | ⬜ blocked on reviewed translations (`INTERNATIONAL_SEO_PLAN.md`) |
| Monitor supplier availability | ⬜ needs calendars (`calendar_sync`) |
| Revenue and commissions | ⬜ needs ledger + affiliate reconciliation; no figures are shown until real data exists |

## Next increments (no approval needed)

1. Taxonomy editor writing to an override table (add category, aliases, country eligibility) with the same
   validation as the JSON.
2. Supplier records CRUD and document checklist (no file storage until D8).
3. Coverage matrix view in the desk (data already computed by `Registry.coverage_matrix`).
