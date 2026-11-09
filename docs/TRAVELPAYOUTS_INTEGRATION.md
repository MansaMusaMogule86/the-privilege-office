# Travelpayouts integration

Research date: 2026-11-10, from Travelpayouts' own help centre (sources at the end). Implementation:
`app/integrations/travelpayouts.py`, tests: `tests/test_travelpayouts.py`.

## What Travelpayouts is — and is not — for this business

Travelpayouts is an **affiliate network**. A partner sends traffic to a brand (Aviasales, Booking.com, Viator…);
the customer books and pays **on the brand's site**; the partner earns a commission that Travelpayouts reports
and pays out. It is not a merchant of record, a payment processor, an accommodation payout system or a source of
bookable inventory for us. In this codebase every Travelpayouts result is labelled an *affiliate referral* and is
kept separate from native bookings and direct supplier reservations (`fulfilment_mode = 'affiliate'`).

## What the documentation confirms is available

| Capability | Access | Conditions (as documented) | Used here |
| --- | --- | --- | --- |
| **Aviasales Data API** — cached fares (`/aviasales/v3/prices_for_dates`, `get_latest_prices`, `grouped_prices`, v1/v2 matrices) | Token in `X-Access-Token` header | "Access is allowed without restrictions, but you must have a token." Prices come from cached searches stored 2–7 days. | ✅ `cheapest_fares()` |
| **Aviasales Flights Search API** (real-time) | Approval | Projects with **MAU from 50,000** only; 100 requests/hour per user IP; results link valid 15 minutes; booking link generated only on click. | ❌ not eligible yet |
| **Partner links API** — `POST /links/v1/create` | Token | 100 requests/min per marker, 10 links per request, project must be subscribed to the brand; some brands unsupported. | ✅ `partner_links()` |
| **Statistics API** — `POST /statistics/v1/execute_query` | `X-Access-Token` | Date filter mandatory; `limit` ≤ 10,000; actions carry `state` paid / processing / canceled. | ✅ `actions()` for reconciliation |
| Brand APIs/feeds: Kiwi.com, GetTransfer, DiscoverCars (brand approval required); Omio, Airalo, Tiqets, WeGoTrip, Viator feeds | Per brand | "Each brand has its own conditions." | ⬜ evaluate per brand |
| **Hotels** | — | **Hotellook closed 2025-10-20**; its API returns errors. Travelpayouts states no other hotel brand offers an API to partners. Hotel programs (e.g. Booking.com, Agoda) are link/widget-based. | ❌ no hotel data API |

Consequence for the brief: accommodation must come from **direct suppliers** (Phase 4) or a separately
contracted bedbank; Travelpayouts can only contribute affiliate links for hotels.

## Adapter design

* `mock` mode by default — deterministic fixtures marked `source="mock"`, never shown as real prices.
* `live` only when `TRAVELPAYOUTS_MODE=live` **and** token **and** marker are set. `status()["tested_live"]`
  is `False`: no credentials have been provided, so no live call has ever been made from this repository.
* HTTPS + host allowlist (`api.travelpayouts.com`) — SSRF guard.
* 6 s timeout; 2 retries with backoff on 5xx/429/network errors; no retry on other 4xx.
* 1 h in-process cache (upstream data is already days old); local throttle 60 calls/min.
* Secrets only from environment; never sent to the browser.

## Display rules when live

* Label fares "cached fare from Aviasales, found <date>, price may have changed" and link out; never "book now".
* Do not display expired prices (`expires_at`).
* Record an `affiliate_clicks` row with a `sub_id` per click; reconcile against `actions()` daily.
* Commission is revenue only when the network reports it `paid`.

## Credentials needed from the owner

`TRAVELPAYOUTS_API_TOKEN`, `TRAVELPAYOUTS_MARKER`, `TRAVELPAYOUTS_PROJECT_ID`, and a list of brand programs the
project has joined. Then run the adapter in live mode against one route and record the result in `QA_REPORT.md`.

## Sources

* [Aviasales Data API](https://support.travelpayouts.com/hc/en-us/articles/203956163)
* [Requirements for Aviasales data API access](https://support.travelpayouts.com/hc/en-us/articles/203956083-Requirements-for-Aviasales-data-API-access)
* [Aviasales Flights Search API: real-time and multi-city search](https://support.travelpayouts.com/hc/en-us/articles/30565016140434)
* [API for Travelpayouts partner links](https://support.travelpayouts.com/hc/en-us/articles/25289759198226-API-for-Travelpayouts-partner-links)
* [API of affiliate programs booking statistics](https://support.travelpayouts.com/hc/en-us/articles/360019864079-API-of-affiliate-programs-booking-statistics)
* [Brands that provide access to APIs and data feeds](https://support.travelpayouts.com/hc/en-us/articles/20384016664594-Brands-that-provide-access-to-APIs-and-data-feeds-for-Travelpayouts-partners)
* [FAQ on the closure of Hotellook](https://support.travelpayouts.com/hc/en-us/articles/29534131568530-FAQ-on-the-closure-of-Hotellook)
* [Hotel affiliate programs on Travelpayouts (blog, verify currency)](https://www.travelpayouts.com/blog/best-hotel-affiliate-program/)
