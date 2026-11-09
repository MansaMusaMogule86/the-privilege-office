# SEO technical audit

Tool: `scripts/seo_audit.py` (in CI; fails on any error-level finding). It crawls every internally linked URL
including pagination, then checks status, robots, canonical, title and description presence/length/duplication,
exactly one `<h1>`, image `alt`, JSON-LD validity, sitemap ↔ index consistency and orphan pages.

## Before / after

| Measure | Before (baseline + new pages) | After this phase |
| --- | --- | --- |
| URLs crawled | 412 | 595 (registry destinations, category landings, 22 previews; pagination followed) |
| Indexable URLs | 304 | **218** |
| Sitemap URLs | 271 | **218** in a sitemap index (core / destinations / experiences), exactly the indexable set |
| Errors | 1 (noindex page in sitemap) | **0** |
| Warnings | 29 (28 orphaned sitemap URLs, 1 duplicate title) | **0** |
| Notices | 22 | 73 (titles 66–69 chars, short descriptions; see backlog) |
| Rendered mojibake | on every page | 0 (test-guarded) |
| Unsupported structured data | `Service` + `Offer(PreOrder)` on 285 reference entries | removed |

Fewer indexable pages is the intended outcome: 120 templated, out-of-market or duplicate-copy entries and
every parameterised view are now `noindex, follow` (still crawlable for link discovery, still useful to users).

## Indexing policy (implemented)

| Page type | Indexed when | Mechanism |
| --- | --- | --- |
| Country hubs, Dubai emirate | Always (reviewed editorial) | `Registry.indexable` |
| Other regions / cities / zones | Verified inventory **or** `content_status: reviewed` (settable in the office desk) | same; 115 live pages currently `noindex, follow` |
| Category landings `/{place}/{category}` | Verified inventory in that category | `render_landing` |
| Coming-soon previews | `content_status: reviewed` | same; all 22 currently `noindex, follow` |
| Planned destinations | Never (404) | `Registry.url` returns None |
| Catalogue entry `/experience/*` | Unique description **and** in-market | `item_indexable` |
| Any URL with a query string (filters, sorts, prefills) | Never | `render()` |
| `/search`, `/request-status`, `/office*`, 404, 500 | Never | `NOINDEX_PATHS`, handlers |
| Redirects | n/a | `/destinations/dubai` → 301; aliases 302 (change to 301 once the URL plan is final) |

## Checks covered elsewhere

* Accessibility & markup balance: `scripts/audit_accessibility.py` — 46 routes, 0 problems.
* Broken links/assets: `scripts/verify_links.py` and the crawl — 0 broken.
* JSON-LD: Organization (home), BreadcrumbList (all), TouristDestination (indexable destinations only),
  ContactPage, HowTo, FAQPage (one real FAQ page; not mass-produced), Article (journal).

## Not yet measurable

* **Core Web Vitals** (targets LCP ≤ 2.5 s, INP ≤ 200 ms, CLS ≤ 0.1 at p75) require field data from a deployed
  origin (CrUX or RUM). Lab notes: single CSS file, no JS framework, hero `fetchpriority="high"`, lazy images,
  explicit image dimensions missing on some cards (CLS risk — backlog).
* hreflang: not emitted because no reviewed translations exist (see `INTERNATIONAL_SEO_PLAN.md`).
* Google Business Profile / NAP: no verified physical office address exists yet; do not create listings until it does.

## Backlog (severity-ranked)

1. **High** — Write reviewed editorial for priority cities so they can be indexed (Abu Dhabi, Marrakech, Galle, Kandy, Ella).
2. **Medium** — Unique descriptions for the 120 templated catalogue entries (currently noindex).
3. **Medium** — `width`/`height` on card images to protect CLS.
4. **Low** — Shorten 24 titles > 65 chars; lengthen 21 descriptions < 50 chars.
5. **Low** — Convert alias redirects from 302 to 301 once the URL map is signed off.
