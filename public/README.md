# The Privilege Office public assets

This folder is populated with **local branded preview images** to prevent missing images offline.
The previews are NOT original DALC photos, verified venue menus, or verified supplier inventory.

**To import actual DALC image binaries** run:

```bash
python scripts/import_dalc_public.py --github
```

You must have GitHub authentication (`gh auth login`) with access to the repository or use
`--source /path/to/DALC_OFFICIAL` if you have the DALC checkout locally.
The importer replaces only assets listed in SOURCE_DALC_MANIFEST.json.

The new category subfolders under `images/` hold distinct category-appropriate artwork for the remaining services,
including cars, yachts, private jets, jet skis, flights, chauffeuring and tours.
These will need verified supplier photography before publishing real bookings.

Image rights for photos in the original DALC repository must be independently verified.
