# Implementation roadmap

Status legend: ✅ done and tested · 🟡 partly done · ⛔ blocked on a decision, credential or contract · ⬜ not started.

| Phase | Scope | Status | Acceptance criteria (measurable) |
| --- | --- | --- | --- |
| 0 | Inventory and verified baseline | ✅ | Tests green at baseline; defects reproduced before fixing (see `AUDIT_REPORT.md`). |
| 1 | Gap audit, research, registry, taxonomy, schema, plan | ✅ | 7/12/9 top-level divisions + 25 districts asserted by tests; taxonomy IDs unique and namespaced; schema applies on PG16 and rejects overlapping holds (CI job `schema`). |
| 2 | Design system, navigation, destination pages | 🟡 | Hierarchical pages for all 110 country/region/city nodes render 200 with 0 a11y findings ✅. Mega-nav still lists only the 3 editorial markets ⬜. Photography per destination ⛔ (licensed images). |
| 3 | Activity inventory, supplier records, discovery | ⬜ | Supplier onboarding flow with document upload and review; ≥1 verified supplier per launch city before any page turns "verified". Fix jet `location` data. |
| 4 | Accommodation marketplace | ⬜ | Owner dashboard, property onboarding with registration number gate, iCal import via SSRF-guarded fetcher, seasonal rates, holds expiring in ≤15 min, zero overlapping claims under a 50-concurrent booking test. |
| 5 | Travelpayouts and other adapters | 🟡 | Adapter with mock mode, host lock, timeouts, retries, cache ✅. Live call verified with real token ⛔. Affiliate click → sub_id → reported action reconciliation ⬜. |
| 6 | Booking engine, payments, admin ops | ⛔ D1–D3 | State machine with every transition logged; idempotent create; webhooks deduplicated; ledger balances to zero per transaction; refunds end-to-end in gateway sandbox. |
| 7 | SEO, localisation, content, search intelligence | 🟡 | SEO audit in CI with 0 errors ✅; noindex rules ✅. hreflang + Arabic/French routes once reviewed translations exist ⬜. Keyword data from a licensed tool ⛔. |
| 8 | Security, a11y, performance, E2E, release | 🟡 | Threat model ✅ (`SECURITY_AND_COMPLIANCE.md`). Pen test, dependency scanning in CI, CWV field data (LCP ≤ 2.5 s, INP ≤ 200 ms, CLS ≤ 0.1 at p75) after deployment ⬜. |

## Next safe milestones (no approval needed)

1. Office desk: add a coverage-matrix view and supplier-records CRUD on SQLite behind the existing session.
2. Supplier onboarding form (`/partners/apply`) storing applications as enquiries of category `partnership`
   with structured fields — no documents stored until object storage is chosen.
3. Per-destination editorial content for priority cities (Abu Dhabi, Marrakech, Galle, Kandy) written and
   reviewed by a human; flip `content_status: reviewed` to make them indexable.
4. Mega-nav and footer driven by the registry (countries → regions).
5. Fix catalogue data defects (jet locations, Dubai-as-country) at source.

## Decisions requiring approval

| ID | Decision | Why it blocks | Recommendation |
| --- | --- | --- | --- |
| D1 | Move transactional data to managed PostgreSQL | Holds, payments and ledgers need row locks, exclusion constraints and backups SQLite cannot give across instances. | Approve PG16 (schema already proven); keep SQLite for local dev. |
| D2 | Payment gateway | Must be selected on actual merchant eligibility per entity and country. | Shortlist and confirm in writing with each provider: Stripe (UAE entities), Network International / Telr / Checkout.com (UAE), CMI (Morocco), local acquirers in Sri Lanka. No code until chosen. |
| D3 | Merchant of record | Determines VAT/tax collection, refunds, chargeback liability and licences. | Start as agent (supplier is MoR, we invoice commission) — lowest regulatory load; revisit after volume. Needs tax adviser sign-off. |
| D4 | First supplier cohort | Nothing can be "verified" or "live" until signed. | 10–20 Dubai suppliers in the three strongest existing collections (restaurants, yachts, cars). |
| D5 | Language order | Translations must be reviewed before publication. | English → Arabic (UAE) → French (Morocco); Sinhala/Tamil later. Budget native reviewers. |
| D6 | Out-of-market hotels (Paris, London, Venice, Tokyo, HK, Singapore, Maldives) | Dilutes positioning; not in sitemap now. | Keep as concierge references, never as marketplace inventory. |
| D7 | Laâyoune-Sakia El Hamra and Dakhla-Oued Ed-Dahab | **Resolved by owner (2026-11-10): live.** | Sensitivity note kept on the records; have counsel review marketing copy and supplier contracts per target jurisdiction. |
| D8 | Hosting and deployment | No deployment exists; CWV and GBP checks need a live origin. | Single VPS or managed container + managed PG in-region; approve before any deploy. |
| D9 | Spending | Keyword tools, image licences, translation, pen test all cost money. | Approve a budget line per item; nothing has been purchased. |
