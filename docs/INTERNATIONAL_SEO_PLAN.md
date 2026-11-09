# International SEO and localisation plan

**Status:** architecture defined; nothing translated is published. Draft Arabic and French names exist in the
registry and taxonomy with `status: draft` and are deliberately not rendered.

## URL structure

Subdirectories on one domain, English at the root to keep every existing URL:

| Locale | Prefix | Launch market | Script / direction |
| --- | --- | --- | --- |
| English | `/` | All | LTR |
| Arabic | `/ar/` | UAE (also Morocco) | RTL — `dir="rtl"`, mirrored layout, Arabic typeface |
| French | `/fr/` | Morocco | LTR |
| Sinhala | `/si/` | Sri Lanka (later) | LTR, Sinhala font |
| Tamil | `/ta/` | Sri Lanka (later) | LTR, Tamil font |

Slugs stay ASCII and identical across locales (`/ar/destinations/uae/dubai`) so registry IDs and redirects
remain simple; titles, headings and body are localised.

## Publication rule

A localised page exists only when every visible string on it is `reviewed`. Partially translated pages
return 404 in that locale (not a machine-translated fallback). This is enforced by reading `translations.status`
when Postgres is live; until then no locale routes are mounted.

## hreflang

Emitted only between pages that exist in each locale: each page lists itself, its reviewed alternates and
`x-default` → English. Sitemap index with one sitemap per locale. Never point hreflang at a noindex page.

## Implementation steps

1. Wrap template strings in a `t()` helper backed by message catalogues (gettext `.po`) — no change to English output.
2. Add `lang`/`dir` to `<html>` from the locale; RTL stylesheet layer using logical properties (`margin-inline`).
3. Locale middleware for `/ar`, `/fr` prefixes; `Content-Language` header; locale switcher only lists reviewed alternates.
4. Localised titles/descriptions, `og:locale` and `og:locale:alternate`.
5. Reviewer workflow in the office desk: draft → in review → reviewed, with reviewer and date.

## Market notes (to verify with native reviewers and search data)

* UAE: bilingual English/Arabic search behaviour; Arabic queries for family and attractions content.
* Morocco: French is dominant for travel commerce online; Arabic and Darija for domestic audiences.
* Sri Lanka: inbound luxury travel searches are largely English from source markets; Sinhala/Tamil matter for
  domestic and supplier-facing pages.

These are hypotheses, not research findings; validate with keyword tools before investing (D9).
