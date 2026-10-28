# The Privilege Office public assets

## What is here

```
public/
  images/                    local media library, served by the app at /media
  images/source/             photography imported from the source media archive
  images/destinations/       destination plates
  branding/                  logo masters (identical to static/img copies)
  datasets/                  reference datasets imported from the source catalogue (JSON)
  documents/  videos/  fonts/  icons/  logos/   reserved; README only
  CATALOG_ASSET_INDEX.json   per-entry local asset map (designed previews)
  SOURCE_MEDIA_MANIFEST.json available archive paths (277 images) — paths only, no rights asserted
```

`images/` holds **designed category previews** — clearly non-photographic plates that identify the entry and
the category. They are *not* original venue photography, verified menus or confirmed inventory.

`images/source/` holds photographs copied from the operator's private source archive:

```bash
export TPO_SOURCE_ARCHIVE=owner/repo        # the archive you hold rights to
python scripts/import_source_media.py --refresh-manifest
python scripts/import_source_media.py --github
python scripts/import_source_media.py --source /path/to/archive        # local checkout
```

The importer writes `images/source/IMPORT_REPORT.json` with sizes and hashes. The resolver prefers
`images/source/**` when a file exists and otherwise falls back to the designed plate, so replacing assets never
requires a code change. If `source/` or `datasets/` is absent entirely, the application still runs: pages render with
plates and the enriched specification fields simply stay empty.

## Rights

**Confirm reuse permission with each venue, operator or photographer before commercial publication.** No image
right is asserted by this repository. `docs/ASSET_AUDIT.md` records what exists, what is duplicated, what is low
resolution and which categories still need verified supplier photography.

`TPO_ASSET_MODE=local` (default) serves this local library. `TPO_ASSET_MODE=remote` forwards venue imagery to an
archive you configure with `TPO_SOURCE_MEDIA_URL`; no third-party host is hard-coded anywhere in the project.

## Privacy

`documents/` must never hold customer or private documents: this directory is served publicly. Enquiry data lives
in `data/privilege.sqlite3` (outside `public/`), and passport photographs are never uploaded at all.
