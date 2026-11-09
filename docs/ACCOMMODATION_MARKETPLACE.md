# Accommodation marketplace architecture

**Status: designed; storage layer verified on PostgreSQL 16; not built into the app.** The site today offers stays
by request only (`/stays`, `/collections/hotels`, `/collections/villas`, destination `…/stays` landings).

## Scope

Property types: entire home, apartment, villa, private room, riad, serviced apartment, hotel, resort — plus the
brief's beachfront, private estate and boutique categories as `accommodation.*` taxonomy entries and amenities.

## Guest experience

| Step | Behaviour | Depends on |
| --- | --- | --- |
| Search | Destination (registry node, including descendants), dates, guests, amenities, property type, accessibility, price band; map view | Published listings with geocoded meeting points (coordinates from a verified source) |
| Results | Only `published` listings from `verified` suppliers; price shown as total for the stay incl. cleaning fee and taxes, deposit stated separately | Rate plans + tax rules |
| Property page | Gallery with rights recorded, amenities, rules, check-in/out, cancellation policy, registration number where the jurisdiction requires it, availability calendar | `properties`, `listing_media`, `inventory_claims` |
| Booking | `instant` or `request_to_book` per listing; hold for 15 minutes during checkout | Booking engine (Phase 6) |
| After stay | Review invited only from a completed booking | `reviews.booking_id` unique |

## Owner and property-manager dashboard

Listing onboarding (documents → review → verified), calendar (manual blocks, iCal import/export), seasonal rate
plans, minimum nights, reservation inbox (accept/decline request-to-book within SLA), payouts and statements,
revenue by month. Supplier users are tenant-scoped (`memberships.supplier_id`, row-level security).

## Double-booking prevention (verified)

All holds, owner blocks, iCal blocks and bookings live in `inventory_claims` under
`EXCLUDE USING gist (unit_id WITH =, during WITH &&)`. The CI `schema` job inserts a booking, then an overlapping
hold, and requires the database to reject it. Booking creation is idempotent on a client key; holds expire and are
swept. iCal imports never overwrite confirmed bookings — conflicts open an office task.

## Verification gates

* A listing cannot be `verified`/`published` without a supplier (check constraint, tested).
* Publishing requires: supplier documents accepted; jurisdiction registration where applicable (e.g. Dubai
  holiday-home permit number stored in `properties.registration_no` — confirm current DET rules with counsel);
  photography rights recorded; cancellation policy attached.
* Unverified listings can exist as `reference` for concierge quoting but are never bookable.

## Build order (Phase 5 of the brief)

1. Supplier + property onboarding in the office desk (no public booking).
2. Property pages and search over published listings, enquiry-only.
3. Calendars + iCal (SSRF-guarded fetcher: HTTPS only, DNS resolved and private ranges blocked, size/time caps).
4. Request-to-book with holds, then instant book — both only after a payment gateway is approved (D2/D3).
5. Owner payouts and statements once the ledger is live.
