# SEO keyword and intent map

**Status: intent architecture only.** No search volumes, difficulty scores or rankings appear here because none
have been measured: that needs a licensed keyword tool (Ahrefs, Semrush or Google Keyword Planner) and is
listed under D9. Every keyword below is a *candidate pattern* to validate, not a claim of demand.

## Template patterns → page types

| Intent | Pattern (EN) | FR (Morocco) | AR (UAE) | Page that should own it | Indexed today? |
| --- | --- | --- | --- | --- | --- |
| Commercial — activity in place | `{activity} {city}` · `private {activity} {city}` | `{activité} {ville} privé` | `{النشاط} في {المدينة}` | City page section or a listing when verified | Only Dubai via collections |
| Commercial — premium | `luxury {category} {city}` · `VIP {category} {city}` | `{catégorie} de luxe {ville}` | `{الفئة} فاخرة {المدينة}` | Collection filtered by destination (needs a clean URL, not `?destination=`) | ⬜ |
| Accommodation | `private villa {city}` · `riad {city}` · `holiday home {city}` | `riad de luxe {ville}` | `فلل خاصة {المدينة}` | Accommodation search per city (Phase 4) | ⬜ |
| Transport | `chauffeur {city}` · `airport transfer {airport}` · `{car class} rental {city}` | `chauffeur privé {ville}` | `سائق خاص {المدينة}` | Transport collection per city | Dubai only |
| Aviation | `private jet charter {origin} to {destination}` | `jet privé {ville}` | `طيران خاص {المدينة}` | `/private-jets` + route guides | ✅ `/private-jets` |
| Informational — planning | `things to do in {region}` · `{region} itinerary {n} days` | `que faire à {ville}` | `أماكن سياحية في {المدينة}` | Reviewed destination guide | Country hubs + Dubai |
| Informational — mobility | `{nationality} visa for {country}` | `visa {pays}` | `تأشيرة {الدولة}` | Mobility desk guides (official-source links only) | `/visas` |
| Navigational — brand | `the privilege office` · `privilege office dubai` | — | — | Home, About, Contact | ✅ |
| Local specialties | `sahara camp merzouga` · `kandy to ella train` · `tea estate stay nuwara eliya` · `hammam marrakech` | `bivouac merzouga` | — | City/zone pages when content is reviewed | ⬜ |

## Priority markets and first pages to earn indexing

1. **Dubai** (inventory exists): restaurants, yachts, cars, beach clubs, chauffeurs — collections are indexable; add
   clean `/destinations/uae/dubai/{collection}` landing pages only once each has ≥ N verified listings.
2. **Abu Dhabi** (no inventory): one reviewed guide page; activities by request.
3. **Marrakech-Safi** (5 reference entries): Marrakech + Agafay guide.
4. **Southern Province, Sri Lanka** (10 reference entries): Galle, Mirissa, Bentota guides.
5. **Central Province** (Kandy, Sigiriya, tea country).

## Rules

* One page per intent; no city × category doorway pages without verified inventory or reviewed unique content.
* Filter combinations stay `noindex`; promote a combination to a clean URL only with unique copy and supply.
* FAQ markup only where the page is genuinely a FAQ.
* Measure with Search Console after deployment; keep the map in sync with `DESTINATION_COVERAGE_MATRIX.md`.
