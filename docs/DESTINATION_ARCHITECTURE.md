# Destination architecture

One data-driven system serves every market, region, city, preview and category page. Adding a destination is a
data or office-desk change, never a new template or route.

## Layers

| Layer | Source | Editable by |
| --- | --- | --- |
| Reviewed baseline | `app/registry/geography.json` (211 nodes), `taxonomy.json` (16 groups, 145 categories) | Developers, via pull request |
| Office configuration | SQLite `destination_settings` (status, SEO title/description, approved intro, content review, hero image) and `destination_custom` (new destinations) | Office staff at `/office/destinations` |
| Runtime | `REGISTRY.reload(settings, custom)` merges both, validates, and rebuilds lookups | Automatic on boot and after every office save |

Every office change is validated by the same rules as the JSON (unique IDs, slug format, unique slugs per country,
reserved category slugs, known statuses). An invalid change is rolled back and the page shows the error.
Every change is written to `admin_audit` with before/after values.

## Hierarchy

`Country > Region (Emirate / Region / Province) > District (Sri Lanka) > City > Area`, plus tourism `zone`s
(e.g. Agafay Desert, Erg Chebbi, Yala National Park, Amalfi Coast). Coverage today:

| Market | Regions | Districts | Cities | Areas | Zones |
| --- | --- | --- | --- | --- | --- |
| United Arab Emirates | 7 emirates (AE-AZ … AE-FU) | — | 15 | 18 | 4 |
| Morocco | 12 regions (MA-01 … MA-12) | — | 37 | 7 | 6 |
| Sri Lanka | 9 provinces (LK-1 … LK-9) | 25 (LK-11 … LK-92) | 27 | 1 | 6 |

All destinations named in the brief as priorities have pages (test `test_priority_destinations_have_short_live_urls`).
Laâyoune-Sakia El Hamra and Dakhla-Oued Ed-Dahab are live at the owner's direction; their records carry a
`sensitivity_note` recommending counsel review of marketing copy and supplier contracts per target jurisdiction.

## Status system

| Status | Public? | URL | Indexed | Example |
| --- | --- | --- | --- | --- |
| `live` | Yes | `/destinations/{country}/{place}` | Only with verified inventory or reviewed content | UAE, Morocco, Sri Lanka and everything in them |
| `coming_soon` | Yes, preview + waitlist | `/coming-soon/{slug}` | Only once content is marked reviewed | Mykonos, Bali, Miami … (22) |
| `planned` | No (404) | — | Never | Spain, Greece, Türkiye … as countries (12) |

Status is inherited: a node without its own status takes the nearest ancestor's. A child can be launched before
its country (Bodrum live while Türkiye stays planned). When a preview goes live its `/coming-soon/` URL
301-redirects to the new destination URL — tested.

**Market status is not supply.** "Live" means the office takes requests there. Whether anything is verified or
bookable is the separate coverage state on every page (`DESTINATION_COVERAGE_MATRIX.md`).

## URL scheme

| Pattern | Serves |
| --- | --- |
| `/destinations` | Directory: Live markets with their regions, Coming soon by continent |
| `/destinations/{country}` | Country hub |
| `/destinations/{country}/{place}` | Region, city or zone — slugs are unique within a country (validated) |
| `/destinations/{country}/{place}/{category}` | Category landing: `stays`, `hotels`, `villas`, `experiences`, `yacht-rentals`, `water-sports`, `desert-safaris`, `restaurants`, `nightlife`, `transport`, `car-rentals`, `chauffeurs`, `wellness`, `culture`, `events` |
| `/destinations/{country}/{category}` | Country-level category landing (category slugs are reserved and can never be place slugs) |
| `/coming-soon/{slug}` | Preview with waitlist |

A city that shares its emirate's slug (Dubai in Dubai, Sharjah in Sharjah…) is presented on the emirate page, so
there is one Dubai page, not two. Old URLs keep working: `/destinations/dubai` → 301 `/destinations/uae/dubai`;
three-segment city URLs from the previous release (`/destinations/sri-lanka/southern/galle`) → 301
`/destinations/sri-lanka/galle`. A category landing is only routable where its service groups exist in that
country (no desert safaris in Sri Lanka), and is linked from a destination page only where reference entries exist —
so crawlers do not meet thousands of empty combinations.

## Taxonomy coverage of the brief's 24 categories

| Brief category | Taxonomy |
| --- | --- |
| Desert safaris and adventures | `desert.*` |
| Yacht rentals and boat charters | `marine.yachts`, `marine.boat-charters` |
| Jet skis and water sports | `marine.jet-skis`, `marine.parasailing`, `marine.wakeboarding` … |
| Scuba diving and snorkelling | `marine.scuba`, `marine.snorkeling`, `marine.freediving` |
| Surfing and kitesurfing | `marine.surfing`, `marine.kitesurfing`, `local.ma-surf`, `local.lk-surf` |
| Helicopter tours and scenic flights | `air.helicopter`, `air.scenic-flights` |
| Private jets and aviation | `air.private-aviation`, `transport.private-jets` |
| Luxury and economy car rentals | `transport.luxury-cars`, `transport.economy-cars`, `transport.supercars`, `transport.suvs` |
| Chauffeurs and airport transfers | `transport.chauffeur`, `transport.airport-transfers` |
| Hotels and luxury resorts | `accommodation.hotels`, `accommodation.resorts`, `accommodation.boutique-hotels` |
| Villas, apartments, riads, holiday homes | `accommodation.villas`, `.apartments`, `.riads`, `.holiday-homes`, `.serviced-apartments`, `.estates` |
| Restaurants and fine dining | `food.restaurants`, `food.fine-dining` |
| Nightclubs, lounges, beach clubs | `entertainment.clubs`, `.lounges`, `.beach-clubs`, `.nightlife` |
| Wellness, spas, retreats | `wellness.*`, `local.lk-ayurveda`, `local.ma-hammam` |
| Historical and cultural experiences | `culture.*`, `local.lk-heritage`, `local.ma-medina-tours` |
| Wildlife safaris and nature tours | `adventure.wildlife-safari`, `local.lk-wildlife`, `marine.dolphin-watching` |
| Hiking and mountain adventures | `adventure.hiking`, `.trekking`, `.climbing`, `local.ma-atlas` |
| Theme parks and family activities | `entertainment.theme-parks`, `.waterparks`, `.family-attractions`, `audience.family` |
| Shopping and personal shopping | `luxury.personal-shopping`, `culture.markets` |
| Concerts and entertainment | `entertainment.concerts`, `.festivals`, `.shows` |
| Private chefs and exclusive dining | `food.private-chefs`, `food.culinary-experiences` |
| Weddings and private events | `special.weddings`, `.proposals`, `.birthdays` |
| Corporate events and group experiences | `special.corporate-retreats`, `special.business-events` |
| VIP concierge and custom itineraries | `luxury.vip`, `luxury.concierge`, `special.itineraries` |

## Launching a destination (no code)

1. `/office/destinations` → **Add a destination** (type, parent, name, slug, status `planned`).
2. Write and approve the introduction, SEO title and description; set a hero image whose rights are recorded.
3. Set status `coming_soon` to publish a preview and open a waitlist, or `live` to accept requests.
4. Mark content **reviewed** only after a person has checked every fact — this is what makes the page indexable.
5. When suppliers are verified (Phase 4/5), coverage turns from "reference entries" to "verified"/"live" automatically.

Multi-instance note: settings are re-read on the instance that saved them. With more than one app instance, move
`destination_settings` to Postgres (`destinations` columns in `0001_core.sql`) and reload on a change notification.
