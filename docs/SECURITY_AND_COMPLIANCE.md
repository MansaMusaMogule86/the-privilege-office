# Security and compliance

## Threat model (STRIDE, current system + planned marketplace)

| Asset | Threat | Current control | Gap / next |
| --- | --- | --- | --- |
| Office desk | Brute-force the shared key | Server-side compare, HMAC session, rate limit per IP | **Fixed:** limit was bypassable via spoofed `X-Forwarded-For`; now trusted only with `TPO_TRUST_PROXY`. Next: per-user accounts + MFA (schema ready). |
| Office mutations | CSRF | Double-submit token bound to session | — |
| Enquiry form | Spam, flooding | Honeypot, consent, origin check, rate limit | Distributed limiter when >1 instance. |
| Request status page | Enumeration of references / emails | Requires reference **and** email; identical error for either mismatch; rate limited; `no-store`; shows stage only | — |
| All pages | XSS | Jinja autoescape, strict CSP (`default-src 'self'`), no inline event handlers | Keep CSP when adding maps/payments (add exact origins only). |
| Integrations | SSRF via provider/iCal URLs | Travelpayouts client: HTTPS + host allowlist | iCal fetcher must resolve DNS, block private/link-local ranges, cap size and time. |
| Supplier data | Cross-tenant access | n/a yet | `memberships.supplier_id` + Postgres row-level security. |
| Payments | Card data exposure | None collected | Hosted fields only (SAQ-A). |
| Webhooks | Forged/replayed events | n/a yet | Signature verification + `webhook_events` dedupe table. |
| Secrets | Leakage | Env only; none in repo; `.env` ignored | Secret manager in deployment; rotate on staff change. |
| Audit | Repudiation | Enquiry activity log | Append-only `audit_log` for all privileged actions. |
| Media/docs | Malicious uploads | No uploads today; passport photos never leave the browser | Object storage, content-type sniffing, AV scan, private buckets. |

## Checks run in this phase

* Ruff with security rules (`S`): clean. Two reviewed suppressions with justification (offline SQL generator,
  host-locked HTTPS client).
* Secrets scan: `git grep` for key/token/password patterns — only placeholders in `.env.example`.
* Dependency scanning: **not run** (no network access to an advisory database from this workspace). Add
  `pip-audit` to CI — listed in `DEPLOYMENT_READINESS.md`.
* Input validation: Pydantic models on every JSON endpoint; form lookups length-capped.

## Compliance — questions for local counsel (not approvals)

Research below is from secondary sources and must be confirmed with qualified advisers in each country.

### United Arab Emirates
* Selling tours/activities: tour-operator / travel-agency licensing with Dubai Department of Economy and Tourism
  (DET) and the equivalent authority in each emirate — confirm whether an online intermediary needs its own licence.
* Short-term rentals (Dubai): holiday-home operations require DET registration/permits per unit, guest
  registration and Tourism Dirham collection (multiple 2026 guides describe this; e.g. Engel & Völkers, GuestReady).
  The schema stores `registration_no` and blocks publishing without it once enforced. Other emirates differ.
* VAT (5%) on commission and/or full price depending on D3.
* Personal data: Federal Decree-Law 45/2021 (PDPL) and DIFC/ADGM regimes if operating there.
* Consumer protection: Federal Law 15/2020 — cancellation and disclosure terms.

### Morocco
* Travel agency licensing (Law 11-16 on travel agencies) — confirm scope for online intermediaries.
* Short-term rental classification/declaration rules for riads and guesthouses; tourist-tax collection.
* Personal data: Law 09-08 and CNDP declarations/authorisations, including cross-border transfers.
* Foreign-exchange regulation (Office des Changes) for collecting/paying out MAD.
* Laâyoune-Sakia El Hamra and Dakhla-Oued Ed-Dahab: live at the owner's direction (D7); the territory's international status is disputed — have counsel review marketing copy, sanctions/consumer rules and supplier contracts for each target market.

### Sri Lanka
* Sri Lanka Tourism Development Authority registration for tourist services and accommodation.
* Personal Data Protection Act No. 9 of 2022 (phased commencement — confirm what is in force).
* Exchange control for LKR collection and payouts; VAT/tourism levies.

### Cross-cutting
* Cookie/consent: currently no non-essential cookies (see `/cookies`). Any analytics needs consent first.
* Terms, privacy, cancellation pages are templates marked "pending legal review" in the UI.
* Reviews: only from completed bookings (`reviews.booking_id` unique) — no fabricated or imported reviews.

## Approval gates (enforced by process)

No spending, live payments, supplier signing, deployment, production database changes or data deletion without
explicit owner approval. None of these have been performed.
