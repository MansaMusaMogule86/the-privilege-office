# Build scope, readiness and decision log

**Project:** The Privilege Office, distinct new source code. **Date:** 2026-10-28.

## What is built and directly executable

- New luxury responsive design with supplied Privilege Office branding and custom UI components.
- SEO-friendly server-rendered routes for home, 18 service collections, filtered catalogue, 1 item route per service, destinations, travel, visa intake, passport atlas, photo inspection, concierge and business.
- 268 total reference/service entries, including 81 imported venue records: 34 restaurants, 18 nightclubs, 22 beach clubs, 7 dining-entertainment. All corresponding original source archive GitHub image paths are referenced.
- Additional selected imported hotel, car, jet, yacht, desert/water/air, wellness and relocation catalogue references, plus explicitly proposed Sri Lanka and Morocco services.
- Working catalogue search, filters, mobile navigation, service detail CTAs, contextual enquiry forms, flight and jet charter enquiry planners.
- Real POST /api/enquiries with request validation, rate limiting, honeypot field, SQLite persistence, customer reference and honest request status.
- Private operator dashboard with secret-based sign in and enquiry status changes when owner configures the secrets.
- Visa guidance intake and a browser-local photograph crop preview. It does not alter facial appearance or issue government certification.
- Container, test suite, asset downloader and environment template.

## Things deliberately not claimed to be complete

- **No live flight ticket issuance**, airline inventory or airfare quoting. Travelpayouts account alone does not grant all required API rights.
- **No hotel room availability confirmation** or actual supplier contract.
- **No licensed jet operator inventory** or real charter quote integration.
- **No payments or refunds**; no card details collected.
- **No government visa submission/decision**, no verified global nationality-based requirements engine.
- **No biometric identity processing**; no server-side storage of passport photos.
- **No verified Sri Lanka/Morocco supplier agreements**. Candidate listings are proposal ideas.
- **No production client authentication, CRM synchronization, reservations, payment reconciliation, or multilingual translated UI**.
- **No tested external CDN image load in restricted runtime**. Images are source GitHub URLs; optionally download them using script when permitted.
- **No third-party image ownership assertion**. The private source archive includes venue photographs that may belong to venues or photographers. Get reuse permissions for live launch.
- **No cross-border data residency or GDPR/PDPL claims**. Review and configure actual infrastructure before processing sensitive documents.

## MAZE decision

Track A: Full online travel agency with instant confirmations. **WATCH** pending supplier connectivity and licensing. Unit economics and distribution uncertain.

Track B: Concierge-led fulfilment with truthful request-to-quote and service catalogues. **SURVIVE CONDITIONALLY**. Fast to test, clear human accountability, no fake inventory. Commercial performance is unvalidated.

Track C: Passport/visa decision and application automation platform. **PIVOT**: source-backed education and human review first, regulated integrations later. Static worldwide visa eligibility rules are unsafe.

The project implements **Track B** as a real front-end and request-to-operator workflow, while reserving integration interfaces for Tracks A/C. Track B must still pass real paid-conversion experiments.

### 30-day market test

Hypothesis: 20 well-qualified Dubai and Sri Lanka prospects will prefer a single owner-managed service versus handling vendors alone. Obtain 20 qualified conversations, 6 concrete quote requests, 2 paid completed engagements. These thresholds are management pilot targets, not statistically calibrated forecasts. Track response times, quote-to-close, supplier reliability, fulfillment complaints and gross contribution after all costs. Do not expand paid traffic until fulfillment and supplier attribution work.

### Safety and launch gates

Before public promotion or taking payment: supplier agreements and licenses, current media rights, legally reviewed privacy policy, published T&Cs and cancellation/refund terms, permanent encrypted/backed-up database, monitoring, TLS, verified external API terms, contact routing and operational ownership.
