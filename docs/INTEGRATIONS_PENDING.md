# Pending integrations

Services that are **deliberately not connected**. Each one requires credentials, a commercial agreement or
regulatory approval that this workspace cannot obtain. Nothing in the interface pretends otherwise.

## 1. Flights — Travelpayouts (or equivalent)
* **Status:** abstraction only. `GET /flights` captures a route, dates, passengers and cabin class and composes
  a brief for the travel desk. No live fares, no inventory, no ticket issuance.
* **Needed:** approved Travelpayouts (or airline/GDS) account, API token, marker ID, documented rate limits,
  commercial terms permitting display of fares, and a cached price-display policy.
* **Env placeholders:** `TRAVELPAYOUTS_MARKER`, `TRAVELPAYOUTS_API_TOKEN`.
* **Where to implement:** `app/main.py` route `/flights` + a new `app/integrations/travelpayouts.py` adapter
  that returns fares only when the token is present, otherwise falls back to the current enquiry flow.

## 2. Hotels and villas — supplier connectivity
* **Status:** reference catalogue with indicative nightly rates from the imported source data. No room
  availability, no rate codes, no instant confirmation.
* **Needed:** a contracted bedbank or direct property agreements, rate-parity permissions, cancellation policy
  mapping, and a per-property content licence for descriptions and imagery.
* **Env placeholder:** `HOTEL_SUPPLIER_API_KEY`.

## 3. Private aviation
* **Status:** aircraft categories and indicative hourly reference rates. No operator certification data, no
  live availability, no charter contracts.
* **Needed:** agreements with licensed operators, certificate of air carrier insurance, ARGUS/Wyvern or
  equivalent verification, and a quotation workflow with positioning and handling cost rules.
* **Env placeholder:** `AIRCRAFT_CHARTER_PROVIDER_KEY`.

## 4. Yachts, vehicles and experience operators
* **Status:** reference catalogue with indicative day rates. Availability and terms are confirmed by the
  operator, per the copy on every page.
* **Needed:** operator agreements, proof of licence and insurance, fuel and marina fee structures, and
  verified photography per hull/vehicle (currently the weakest asset area — see `docs/ASSET_AUDIT.md`).

## 5. Payments
* **Status:** none. No card fields exist on any page, and no amount is ever charged.
* **Needed:** merchant account (e.g. Stripe/Telr/Checkout.com), PCI scope decision, deposit and refund policy,
  invoicing terms, and idempotent webhook handling with reconciliation.
* **Env placeholder:** `PAYMENT_PROVIDER_SECRET`.

## 6. Visa rules and government submissions
* **Status:** guidance only. The desk produces document checklists from general principles and never asserts
  eligibility or processing time. The photo workspace runs entirely in the browser.
* **Needed:** a licensed travel-requirements data feed (e.g. Timatic/IATA or a national authority feed),
  written confirmation of what a third party may legally submit, appointment-provider agreements, and a
  privacy impact assessment for document handling.
* **Not implemented on purpose:** eligibility scoring, approval probabilities, generated identity photographs.

## 7. Artificial intelligence for the concierge desk
* **Status:** deterministic rule-based parsing only. This is an operator detail, so guest pages do not show it;
  `GET /api/health` reports `concierge.provider = "not configured"`.
* **Needed:** an approved provider, data-processing terms covering customer text, an evaluation set, a
  human-review gate and a documented fallback. The parser already returns a structured draft that an LLM
  adapter could populate (`app/concierge.py`, keyed on `TPO_LLM_PROVIDER`).

## 8. Email, SMS and WhatsApp delivery
* **Status:** none. References are generated and persisted; no message is sent. Operators must poll `/office`
  or read the CSV export.
* **Needed:** an SMTP or transactional provider, sender-domain verification (SPF/DKIM/DMARC), notification
  templates, and unsubscribe handling for marketing messages.

## 9. Maps and geospatial
* **Status:** venue coordinates imported from the source data are used only to build outbound OpenStreetMap
  links. No map tiles or SDK are embedded.
* **Needed:** a tile provider or self-hosted map style, plus a usage policy review, before embedding a map.

## 10. Analytics, monitoring and backups
* **Status:** none. All dashboard figures are computed from stored rows in the local SQLite database.
* **Needed:** error monitoring, uptime checks, log aggregation, an encrypted backup schedule and a restore
  drill — plus a managed database if the service is ever run on more than one instance.

## Gatekeeping rule

Until an item above is delivered with credentials and written approval, the corresponding feature must stay in
its current state: **enquiry-led, human-confirmed, and explicit in the interface about what has not been
verified.**
