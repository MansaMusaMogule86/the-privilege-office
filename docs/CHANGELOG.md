# Implementation changelog

## 2026-12-17 — Concierge parsing and waitlist export

* Concierge desk matches whole place names only ("professional" no longer reads as Fes, "gallery" as Galle),
  recognises more places including Dakhla, Tangier, Agadir, Essaouira and Ella, and files Abu Dhabi and the other
  emirates under "Other UAE Emirates". In "from Dubai to Dakhla" the destination is Morocco.
* Date ranges such as "10-15 January" and "28 December to 3 January" fill both dates.
* Waitlist CSV neutralises spreadsheet formulas, as the enquiry export already did.
* AI provider status removed from guest pages; it remains in `/api/health`.

## 2026-11-10 — Global destination expansion

* **Destination status system**: `live`, `coming_soon`, `planned`, inherited down the hierarchy, configurable in the
  office desk without code. UAE, Morocco and Sri Lanka live; 22 coming-soon previews; 12 planned parent countries.
* **Short place URLs** `/destinations/{country}/{place}` and category landings `/{place}/{category}` (15 types);
  emirate-and-city duplicates merged into one page; permanent redirects from previous URLs.
* **Coming-soon previews** with factual overview, anticipated services, honest "not yet operational" copy, and a
  consented waitlist (form without JavaScript + JSON API), stored in SQLite.
* **Global navigation** Home · Destinations · Experiences · Stays · Transport · Concierge · About · Contact, with
  mega menus; new `/stays` and `/transport` hubs; Dining, Visas, Business kept and linked from menus.
* **Destination directory** separating Live (with every region) and Coming soon (by continent).
* **Home hero** now features the three live markets and a coming-soon entry; "Live markets" stat corrected
  (previously counted 11 "destinations" including Paris and Tokyo hotel references).
* **Office desk**: Destinations (status, SEO metadata, approved intro, content review, hero image, add destination,
  audit trail) and Waitlist (counts, CSV) sections.
* **Sitemap index** with `core`, `destinations`, `experiences` child sitemaps, indexable URLs only.
* **Search Console readiness**: `TPO_SEARCH_CONSOLE_TOKEN` renders the verification meta tag.
* Dakhla-Oued Ed-Dahab and Laâyoune-Sakia El Hamra opened at the owner's direction (sensitivity note kept).
* Postgres schema: destination status/SEO columns and a `waitlist` table; seed regenerated; verified on PG16.
* Tests 149 → 190; accessibility sweep 40 → 46 routes.

## 2026-11-10 — Marketplace phase 1

Destination registry (7 emirates, 12 regions, 9 provinces, 25 districts), versioned taxonomy, honest coverage and
indexing, Postgres schema with double-booking guard, Travelpayouts adapter (mock), SEO audit gate, rate-limit
bypass fix, removal of unsupported structured data, 17 planning documents.

## 2026-11-10 — Site repair

Mojibake on every page fixed; dict-method leak fixed on five pages; contact, how-it-works, FAQ, partners, services,
request status, cookies, cancellation and accessibility pages added; 500 page; `/office/login` GET.
