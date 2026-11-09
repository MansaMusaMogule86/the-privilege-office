# Coming-soon destination system

## What is live today

22 previews at `/coming-soon/{slug}`, grouped on `/destinations#coming-soon` by continent:

* **Europe** — Puerto Banús & Marbella, Ibiza, Mykonos, Santorini, Saint-Tropez, Monaco, Amalfi Coast, Lake Como, Bodrum
* **Asia** — Bali, Phuket, Koh Samui, Maldives, Singapore
* **Indian Ocean & Africa** — Seychelles, Mauritius, Zanzibar, Cape Town
* **Americas** — Miami, Tulum, Cancún, Punta Cana

Each page has: a clear **Coming soon** badge; a one-paragraph factual overview (widely documented geography
only — no venues, operators, prices or dates); "Services we intend to offer" drawn from the shared taxonomy;
a "Not yet operational" statement; a waitlist; a link to ask the office about a trip today; and other previews.

## Honesty rules (enforced)

* No inventory: the catalogue is never shown on a preview (the registry places legacy items only in live markets).
* No prices, suppliers, availability or launch dates in the template; a test asserts no price or "Book now"
  appears in the page body.
* `noindex, follow` and excluded from the sitemap until an office user marks the content **reviewed**.
* Planned parent countries return 404; only the preview itself is public.

## Photography

The brief asks for destination photography. None is licensed in the repository, and images must not be pulled from
the web without rights. Previews therefore render a typographic hero by default. To add photography: upload a
licensed file under `public/images/destinations/` or `static/img/`, record the licence in `docs/ASSET_AUDIT.md`,
then set the path in the office desk (only local `/static` or `/media` paths are accepted).

## Waitlist

* Form posts to `/coming-soon/{slug}/waitlist` (works without JavaScript); JSON API `POST /api/waitlist`.
* Requires explicit consent ("emailed once when {destination} opens"); honeypot; origin check; rate limit
  (`TPO_LIMIT_WAITLIST`, default 10 per 15 min per address); one registration per destination and email.
* Interests are limited to taxonomy groups shown on the page.
* Office: `/office/waitlist` with per-destination counts and CSV export. Registrants consented to one message
  about one destination — the page says so, and the export should not be used for other mailings.
* No email is sent by the site (no provider is connected). When a destination launches, export the list and send
  the single announcement from an approved provider with unsubscribe handling.

## Launch flow

`coming_soon` → office sets `live` → the preview URL 301-redirects to `/destinations/{country}/{slug}` and the
destination page takes requests; coverage then reflects real supplier records.
