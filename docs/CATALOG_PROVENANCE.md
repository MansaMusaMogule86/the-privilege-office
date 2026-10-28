# Imported catalogue provenance

## Where the reference data came from

The catalogue, the reference datasets in `public/datasets/` and the photography in `public/images/source/`
were imported from a **private source archive** supplied out of band by the operator. That archive is not
part of this repository and is not fetched by default; the importers in `scripts/` accept it as
`--repo owner/repo` or `TPO_SOURCE_ARCHIVE` when an operator wants to replay an import.

Because the archive is private, provenance is recorded as **verifiable facts** rather than a public link:

| Recorded | Where |
| --- | --- |
| Per-dataset source path, byte size, SHA-256 prefix, entry count, fetch date | `public/datasets/MANIFEST.json` |
| Per-image path, byte size, SHA-256 prefix | `public/images/source/IMPORT_REPORT.json` |
| The 277 archive paths available for import | `public/SOURCE_MEDIA_MANIFEST.json` |
| Import date and branch | both manifests (`refreshed_at`, `branch`) |

Anyone holding the original archive can re-run an import and compare the hashes; nobody needs the archive
to run the site, because every asset used in production is either bundled locally or a designed plate.

## Reuse rights

**Not established by this import.** Media can be copyright-controlled by third parties. Every image must be
replaced or licensed with confirmed permission from the venue, operator or photographer before commercial
publication — `docs/ASSET_AUDIT.md` lists what needs attention and
`docs/GO_LIVE_CHECKLIST.md` makes it a launch gate.

## Image reference conventions used

- `public/images/restaurants/<venue>/image1.jpg` and `image2.jpg`
- `public/images/nightclubs/<venue>/image1.jpg` and `image2.jpg`
- `public/images/beach_clubs/<venue>/image1.jpg` and `image2.jpg`
- `public/images/dining_entertainment/<venue>/image1.jpg`
- `public/images/hotels/<hotel>.jpg`
- `public/images/desert-adventures/Aristodesert/image1.png`

The exact venue directory names were copied from the archive's tree listings, which is why the resolver can
locate a photograph for a venue by its directory name. 81 original `image1.jpg` paths were matched; other
services use the archive's descriptive copy or operator-written concepts, and those entries carry a designed
brand plate instead of supplier photography.

## What is not claimed

No listed venue is described as an existing Privilege Office supplier, and no live rates, ratings,
guaranteed availability or partnership status are claimed anywhere in the catalogue. Derived figures are
labelled as reference values pending supplier confirmation, and `/api/health` reports the concierge
provider honestly as `not configured` until a provider is contracted.
