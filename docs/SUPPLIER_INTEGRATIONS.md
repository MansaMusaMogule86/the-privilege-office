# Supplier integrations

No supplier integration is connected. This document records what each candidate would provide and what must be
true before code is written. Nothing here is hardcoded as a chosen provider.

| Need | Option | Model | Evidence / status | Before building |
| --- | --- | --- | --- | --- |
| Flights (cached fares, links) | Travelpayouts — Aviasales Data API | Affiliate | Documented open to partners with a token; adapter built in mock mode | Token + marker; one live test |
| Flights (real-time search) | Aviasales Flights Search API | Affiliate | Requires ≥ 50,000 MAU | Not eligible |
| Transfers | GetTransfer via Travelpayouts | Affiliate API | Brand approval required | Apply; compare with direct chauffeur suppliers |
| Car rental | DiscoverCars via Travelpayouts | Affiliate API | Brand approval required | Apply; keeps luxury fleet direct |
| Tours & activities | Viator / Tiqets / WeGoTrip feeds via Travelpayouts | Affiliate feed | Listed by Travelpayouts; no approval for feeds | Decide whether affiliate inventory fits a curated brand |
| Hotels | Travelpayouts hotel programs (Booking.com, Agoda…) | Affiliate links only | No hotel data API since Hotellook closed (2025-10-20) | Links/widgets only, labelled as referrals |
| Hotels (bookable) | Bedbank or direct contracts | Wholesale / direct | Not researched in depth | Commercial agreement, rate parity, content licence |
| Holiday homes & villas | Direct property managers (Phase 4 marketplace) | Direct, request-to-book or instant | Schema ready; DET permit field | Registration numbers verified per unit |
| Yachts, cars, experiences (Dubai) | Direct operators | Quote → manual confirmation | 233 reference entries, 0 verified | Licence, insurance, fee structures, photo rights |
| Private aviation | Licensed operators/brokers | Quote | Reference categories only | AOC/insurance verification, positioning rules |
| Calendars | iCal import/export | Sync | Schema (`calendar_sync`, `ical_export_token`) | SSRF-guarded fetcher; conflict policy |
| Payments | D2 | — | Not selected | See `BOOKING_AND_PAYMENT_ARCHITECTURE.md` |
| Maps | Tile provider / self-hosted | — | Outbound OSM links only today | Terms review, CSP origins, coordinates from a verified source |
| Email/SMS/WhatsApp | Transactional provider | — | None | SPF/DKIM/DMARC; templates; consent |

## Adapter contract (all providers)

`status()` (mode, configured, tested_live) · typed results · timeouts and bounded retries · host allowlist ·
local throttle · cache with documented TTL · secrets from environment only · mock mode with labelled fixtures ·
webhook signature verification where the provider supports it · every result tagged with its fulfilment mode.
`app/integrations/travelpayouts.py` is the reference implementation.
