# Product requirements

## Positioning

A private office that arranges travel, experiences, stays, mobility and business services across the UAE,
Morocco and Sri Lanka — concierge-led first, marketplace capabilities added only where verified supply exists.
It is not an instant-booking OTA today and must never present itself as one.

## Users and roles

| Role | Needs | Status |
| --- | --- | --- |
| Guest (anonymous) | Discover destinations and services, request anything, track a request | ✅ discovery, requests, status lookup |
| Guest (account) | Wishlist, booking history, saved travellers, receipts | ⬜ schema only |
| Supplier member/admin | Onboard, upload licences, manage listings, calendars, rates, accept requests, see payouts | ⬜ schema only |
| Concierge (office) | Triage enquiries, quote, confirm, notes, assignment | ✅ shared-key desk |
| Finance | Settlements, refunds, reconciliation | ⬜ |
| Admin | Coverage, suppliers, content review, translations, SEO health | 🟡 coverage report generated |

## Functional requirements

| ID | Requirement | Acceptance | Status |
| --- | --- | --- | --- |
| FR-1 | Destination hierarchy Country > Region > (District) > City > Area, plus zones | All 7/12/9 divisions + 25 districts present; every page renders | ✅ |
| FR-2 | Every destination exposes the full taxonomy with honest status | Status per group from computed coverage; "Request an experience" where unfulfilled | ✅ |
| FR-3 | Extensible taxonomy | New category = JSON append, no route/template change | ✅ |
| FR-4 | Indexing only for verified inventory or reviewed content | `noindex` + sitemap exclusion otherwise; CI gate | ✅ |
| FR-5 | Enquiry with reference, consent, anti-abuse | Existing | ✅ |
| FR-6 | Request status lookup without exposing content | Reference + email; stage only | ✅ |
| FR-7 | Supplier onboarding with document verification | Listing cannot be `verified` without supplier (DB constraint) | 🟡 constraint only |
| FR-8 | Accommodation search: dates, guests, amenities, map, calendar | — | ⬜ Phase 4 |
| FR-9 | No double booking | DB exclusion constraint + idempotent create | 🟡 schema proven |
| FR-10 | Five fulfilment workflows kept separate | `fulfilment_mode` | 🟡 schema |
| FR-11 | Affiliate referrals labelled and reconciled | Adapter + sub_id + statistics | 🟡 adapter (mock) |
| FR-12 | AED/MAD/LKR settlement, display currencies with dated FX | — | ⬜ |
| FR-13 | Localised EN/AR/FR, reviewed-only publication | — | ⬜ |
| FR-14 | Admin control centre (coverage, GBV, funnels, SLAs, CWV) | Real data or labelled demo | 🟡 coverage only |

## Non-functional

* Accessibility WCAG 2.2 AA (automated sweep 0 findings; manual screen-reader pass outstanding).
* Performance: LCP ≤ 2.5 s, INP ≤ 200 ms, CLS ≤ 0.1 at p75 field data (to be measured after deploy).
* Security per `SECURITY_AND_COMPLIANCE.md`; no card data ever stored.
* Honesty constraints: never invent suppliers, prices, availability, reviews or attractions; never claim an
  integration is connected unless tested.

## Out of scope until approved

Live payments, supplier contracts, deployment, paid tools, production database changes (D1–D9).
