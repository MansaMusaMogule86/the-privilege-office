"""Local media resolution for the catalogue and editorial pages.

`public/images/**` holds the local preview library that ships with the project, so the site
renders completely offline. `TPO_ASSET_MODE=remote` forwards venue imagery to a source archive the
operator controls; that archive is configured with `TPO_SOURCE_MEDIA_URL` and is empty by default,
in which case every request is served from the local library or a designed brand plate.

Media is served at `/media/<path under public/images>` by main.py.
"""
from __future__ import annotations

import json
import os
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ROOT / "public"
MEDIA_ROOT = PUBLIC / "images"
MEDIA_URL = "/media"
# No third-party host is hard-coded: an operator who has confirmed reuse rights points this at
# their own archive, for example https://raw.githubusercontent.com/<owner>/<repo>/<branch>/<dir>
SOURCE_MEDIA_URL = os.environ.get("TPO_SOURCE_MEDIA_URL", "").strip().rstrip("/")

IMAGE_MODES = {"local", "remote"}
IMAGE_EXTENSIONS = ("jpg", "jpeg", "webp", "png", "avif")

# Owner-managed photography slots (see public/images/MEDIA_SLOTS.md and scripts/scaffold_media.py):
#   listings/<item-id>/image1..image6.<ext>          per catalogue entry, preferred over everything else
#   destinations/<country>/hero.<ext>                 country hero
#   destinations/<country>/<place>/hero.<ext>         region, city, zone or coming-soon preview hero
#   categories/<group>/hero.<ext>                     service group image
#   categories/<group>/<category>/hero.<ext>          individual service category image
# Drop a rights-cleared file into a slot and the site uses it on the next request; no code change.

# Branded, clearly non-photographic fallbacks used when nothing else resolves.
FALLBACKS = {
    "default": "/static/img/fallback-editorial.jpg",
    "restaurants": "/static/img/fallback-editorial-dining.jpg",
    "nightclubs": "/static/img/fallback-editorial-night.jpg",
    "beach_clubs": "/static/img/fallback-editorial-coast.jpg",
    "dining_entertainment": "/static/img/fallback-editorial-dining.jpg",
    "hotels": "/static/img/fallback-editorial.jpg",
    "villas": "/static/img/fallback-editorial.jpg",
    "cars": "/media/car-rentals/cars-rolls-royce-ghost/image1.jpg",
    "yachts": "/media/yachts/yachts-azimut-63/image1.jpg",
    "jets": "/media/private-jets/jets-cessna-citation-m2/image1.jpg",
    "desert": "/media/desert-adventures/Aristodesert/image1.png",
    "water": "/media/water-sports/water-yamaha-vx-deluxe-jet-ski/image1.jpg",
    "air": "/media/activities/air/air-dubai-skyline-helicopter-tour/image1.jpg",
    "culture": "/media/activities/culture/culture-museum-of-the-future/image1.jpg",
    "wellness": "/media/activities/wellness/wellness-royal-hammam-ritual/image1.jpg",
    "flights": "/media/flights/flights-business-class-travel/image1.jpg",
    "chauffeurs": "/media/transfers/chauffeurs-executive-chauffeur/image1.jpg",
    "business": "/media/business-services/business-business-incorporation/image1.jpg",
    "events": "/media/events/events-private-celebration/image1.jpg",
}

# Category landing imagery used by hubs, mega menus and hub heroes.
# Venue categories use real source photography; categories with no verified supplier photography
# use a generated brand plate (static/img/plate-*.jpg) rather than another supplier's picture.
CATEGORY_HERO = {
    "restaurants": "/media/source/restaurants/Nobu/image1.jpg",
    "nightclubs": "/media/source/nightclubs/Ora/image1.jpg",
    "beach_clubs": "/media/source/beach_clubs/Nikki_Beach/image1.jpg",
    "dining_entertainment": "/media/source/dining_entertainment/Billionaire/image1.jpg",
    "hotels": "/static/img/plate-villas.jpg",
    "villas": "/static/img/plate-villas.jpg",
    "cars": "/static/img/plate-cars.jpg",
    "yachts": "/static/img/plate-yachts.jpg",
    "jets": "/static/img/plate-jets.jpg",
    "desert": "/static/img/plate-desert.jpg",
    "water": "/static/img/plate-water.jpg",
    "air": "/static/img/plate-air.jpg",
    "wellness": "/static/img/plate-wellness.jpg",
    "culture": "/static/img/plate-culture.jpg",
    "events": "/static/img/plate-events.jpg",
    "business": "/static/img/plate-business.jpg",
    "flights": "/static/img/plate-flights.jpg",
    "chauffeurs": "/static/img/plate-transfers.jpg",
}

DESTINATION_IMAGE = {
    "dubai": "/media/source/beach_clubs/Nikki_Beach/image1.jpg",
    "sri-lanka": "/media/destinations/sri-lanka.jpg",
    "morocco": "/media/destinations/morocco.jpg",
}

HERO_IMAGE = "/media/source/beach_clubs/Nikki_Beach/image1.jpg"


def asset_mode() -> str:
    mode = os.environ.get("TPO_ASSET_MODE", "local").strip().lower()
    return mode if mode in IMAGE_MODES else "local"


@lru_cache(maxsize=1)
def media_review() -> dict[str, dict]:
    """Files hidden after manual review (wrong venue, not a menu, stock images…): public/images/MEDIA_REVIEW.json."""
    path = MEDIA_ROOT / "MEDIA_REVIEW.json"
    try:
        return json.loads(path.read_text(encoding="utf-8")).get("hidden", {})
    except (OSError, json.JSONDecodeError):
        return {}


@lru_cache(maxsize=1)
def asset_index() -> dict[str, str]:
    """id -> path relative to public/images, from CATALOG_ASSET_INDEX.json."""
    index_path = PUBLIC / "CATALOG_ASSET_INDEX.json"
    mapping: dict[str, str] = {}
    if not index_path.exists():
        return mapping
    try:
        data = json.loads(index_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return mapping
    for row in data.get("generated_local_service_assets", []):
        ident = str(row.get("id", ""))
        path = str(row.get("path", ""))
        marker = "/public/images/"
        if ident and marker in path:
            mapping[ident] = path.split(marker, 1)[1]
    return mapping


class MediaResolver:
    """Resolves catalogue, category and destination imagery to served URLs."""

    def __init__(self) -> None:
        self.root = MEDIA_ROOT
        self.index = asset_index()

    # --- primitives -----------------------------------------------------
    def url_for_relative(self, relative: str) -> str:
        return f"{MEDIA_URL}/{str(relative).strip('/')}"

    def exists(self, relative: str) -> bool:
        relative = str(relative).strip("/")
        return bool(relative) and relative not in media_review() and (self.root / relative).exists()

    def best(self, relative: str) -> str:
        """Prefer imported source photography, fall back to the designed preview plate."""
        if not relative:
            return ""
        if self.exists(f"source/{relative}"):
            return f"source/{relative}"
        return relative if self.exists(relative) else ""

    def first_image(self, folder: str, stems: tuple[str, ...] = ("hero", "image1")) -> str:
        """Relative path of the first image named like one of ``stems`` inside ``folder``, or ''."""
        for stem in stems:
            for extension in IMAGE_EXTENSIONS:
                candidate = f"{folder.strip('/')}/{stem}.{extension}"
                if self.exists(candidate):
                    return candidate
        return ""

    def listing_frames(self, item) -> list[str]:
        folder = f"listings/{getattr(item, 'id', '')}"
        return [found for n in range(1, 7) if (found := self.first_image(folder, (f"image{n}",)))]

    def destination_image(self, country_slug: str, place_slug: str = "") -> str:
        folder = f"destinations/{country_slug}" + (f"/{place_slug}" if place_slug else "")
        found = self.first_image(folder)
        return self.url_for_relative(found) if found else ""

    def category_image(self, group_id: str, category_slug: str = "") -> str:
        """Image for a taxonomy category, falling back to its group's image; '' when neither exists."""
        for folder in ([f"categories/{group_id}/{category_slug}"] if category_slug else []) + [f"categories/{group_id}"]:
            found = self.first_image(folder)
            if found:
                return self.url_for_relative(found)
        return ""

    def relative_for(self, item) -> str:
        """Best relative path under public/images for a catalogue item, or ''."""
        owner_frames = self.listing_frames(item)
        if owner_frames:
            return owner_frames[0]
        category = getattr(item, "category", "")
        source_dir = getattr(item, "source_dir", "") or ""
        if source_dir:
            for frame in ("image1.jpg", "image1.png", "image2.jpg"):
                found = self.best(f"{category}/{source_dir}/{frame}")
                if found:
                    return found
        hotel_file = getattr(item, "hotel_file", "") or ""
        if hotel_file:
            found = self.best(f"hotels/{hotel_file}")
            if found:
                return found
        candidate = self.index.get(getattr(item, "id", ""), "")
        if candidate:
            found = self.best(candidate)
            if found:
                return found
        return ""

    def frames_for(self, item) -> list[str]:
        """Every local frame that genuinely belongs to this item, hero first."""
        owner_frames = self.listing_frames(item)
        if owner_frames:
            return owner_frames
        relative = self.relative_for(item)
        if not relative:
            return []
        frames = [relative]
        parent = Path(relative).parent
        if parent == Path("."):
            return frames
        name = Path(relative).name
        for extra in ("image2.jpg", "image2.png", "image3.jpg"):
            if extra != name and self.exists(f"{parent.as_posix()}/{extra}"):
                frames.append(f"{parent.as_posix()}/{extra}")
        return frames

    def local_path(self, item) -> Path | None:
        relative = self.relative_for(item)
        return (self.root / relative) if relative else None

    # --- public URLs ----------------------------------------------------
    def primary(self, item) -> str:
        source_dir = getattr(item, "source_dir", "") or ""
        relative = self.relative_for(item)
        if source_dir and SOURCE_MEDIA_URL and asset_mode() == "remote":
            return f"{SOURCE_MEDIA_URL}/{item.category}/{source_dir}/image1.jpg"
        if relative:
            return self.url_for_relative(relative)
        if source_dir and SOURCE_MEDIA_URL:
            return f"{SOURCE_MEDIA_URL}/{item.category}/{source_dir}/image1.jpg"
        return self.fallback(getattr(item, "category", ""))

    def gallery(self, item) -> list[str]:
        frames = [self.url_for_relative(rel) for rel in self.frames_for(item)]
        if frames:
            return frames
        primary = self.primary(item)
        return [primary] if primary else []

    def has_local_gallery(self, item) -> bool:
        return len(self.frames_for(item)) > 1

    def menu(self, item) -> str:
        """URL of a real menu for this venue, or ''.

        Only genuine menus count: an owner upload (listings/<id>/menu.*) or an imported source menu that passed
        review (MEDIA_REVIEW.json). Designed "menu awaiting import" plates are never offered as a menu.
        """
        owned = self.first_image(f"listings/{getattr(item, 'id', '')}", ("menu",))
        if owned:
            return self.url_for_relative(owned)
        source_dir = getattr(item, "source_dir", "") or ""
        if not source_dir:
            return ""
        found = self.first_image(f"source/{getattr(item, 'category', '')}/{source_dir}", ("menu",))
        return self.url_for_relative(found) if found else ""

    def framed(self, item) -> bool:
        """True when the item has real photography of its own (not a designed plate)."""
        return self.relative_for(item).startswith(("source/", "listings/"))

    def fallback(self, category: str) -> str:
        return FALLBACKS.get(category, FALLBACKS["default"])

    def hero(self, category: str) -> str:
        from .registry import LEGACY_MAP  # local import: the registry imports the catalogue, which imports media

        if category in LEGACY_MAP:
            group_id, category_id = LEGACY_MAP[category]
            owned = self.category_image(group_id, category_id.split(".", 1)[1])
            if owned:
                return owned
        candidate = CATEGORY_HERO.get(category) or FALLBACKS["default"]
        if candidate.startswith(MEDIA_URL):
            found = self.best(candidate[len(MEDIA_URL):].lstrip("/"))
            if found:
                return self.url_for_relative(found)
        return candidate

    def destination(self, slug: str) -> str:
        candidate = DESTINATION_IMAGE.get(slug, FALLBACKS["default"])
        if candidate.startswith(MEDIA_URL):
            found = self.best(candidate[len(MEDIA_URL):].lstrip("/"))
            if found:
                return self.url_for_relative(found)
        return candidate

    def editorial(self, name: str) -> str:
        """Named editorial image under public/images/editorial when generated."""
        rel = f"editorial/{name}"
        return self.url_for_relative(rel) if self.exists(rel) else self.fallback("default")


resolver = MediaResolver()

