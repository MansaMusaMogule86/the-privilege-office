"""Local media resolution for the catalogue and editorial pages.

`public/images/**` holds the local preview library that ships with the project, so the
site renders completely offline. Venue records keep a reference to the original DALC
repository path convention; `TPO_ASSET_MODE=remote` switches those to the GitHub source
URLs when the operator has confirmed reuse rights.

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
DALC_RAW = "https://raw.githubusercontent.com/mansa-s-projects/DALC_OFFICIAL/master/public/images"

IMAGE_MODES = {"local", "remote"}

# Branded, clearly non-photographic fallbacks used when nothing else resolves.
FALLBACKS = {
    "default": "/static/img/fallback-editorial.jpg",
    "restaurants": "/static/img/fallback-editorial-dining.jpg",
    "nightclubs": "/static/img/fallback-editorial-night.jpg",
    "beach_clubs": "/static/img/fallback-editorial-coast.jpg",
    "dining_entertainment": "/static/img/fallback-editorial-dining.jpg",
    "hotels": "/media/hotels/burj-al-arab.jpg",
    "villas": "/media/villas/villas-palm-jumeirah-signature-villa/image1.jpg",
    "cars": "/media/car-rentals/cars-rolls-royce-ghost/image1.jpg",
    "yachts": "/media/yachts/yachts-azimut-63/image1.jpg",
    "jets": "/media/private-jets/image1.jpg",
    "desert": "/media/desert-adventures/Aristodesert/image1.png",
    "water": "/media/water-sports/image1.jpg",
    "air": "/media/activities/air/air-dubai-skyline-helicopter-tour/image1.jpg",
    "culture": "/media/activities/culture/culture-museum-of-the-future/image1.jpg",
    "wellness": "/media/activities/wellness/wellness-royal-hammam-ritual/image1.jpg",
    "flights": "/media/flights/flights-business-class-travel/image1.jpg",
    "chauffeurs": "/media/transfers/chauffeurs-executive-chauffeur/image1.jpg",
    "business": "/media/business-services/business-business-incorporation/image1.jpg",
    "events": "/media/events/events-private-celebration/image1.jpg",
}

# Category landing imagery used by hubs, mega menus and hub heroes.
CATEGORY_HERO = {
    "restaurants": "/media/restaurants/Nobu/image1.jpg",
    "nightclubs": "/media/nightclubs/Ora/image1.jpg",
    "beach_clubs": "/media/beach_clubs/Nikki_Beach/image1.jpg",
    "dining_entertainment": "/media/dining_entertainment/Billionaire/image1.jpg",
    "hotels": "/media/hotels/burj-al-arab.jpg",
    "villas": "/media/villas/villas-oceanfront-galle-residence/image1.jpg",
    "cars": "/media/car-rentals/cars-lamborghini-huracan/image1.jpg",
    "yachts": "/media/yachts/yachts-sunseeker-116/image1.jpg",
    "jets": "/media/private-jets/image1.jpg",
    "desert": "/media/activities/desert/desert-hot-air-balloon-sunrise/image1.jpg",
    "water": "/media/water-sports/image1.jpg",
    "air": "/media/activities/air/air-palm-skydiving-experience/image1.jpg",
    "wellness": "/media/activities/wellness/wellness-luxury-spa-retreat/image1.jpg",
    "culture": "/media/activities/culture/culture-old-dubai-private-tour/image1.jpg",
    "events": "/media/events/events-wedding-planning/image1.jpg",
    "business": "/media/business-services/business-free-zone-setup/image1.jpg",
    "flights": "/media/flights/flights-first-class-travel/image1.jpg",
    "chauffeurs": "/media/transfers/chauffeurs-vip-airport-meet-greet/image1.jpg",
}

DESTINATION_IMAGE = {
    "dubai": "/media/herodubai/hero-dubai-skyline.jpg",
    "sri-lanka": "/media/destinations/sri-lanka.jpg",
    "morocco": "/media/destinations/morocco.jpg",
}


def asset_mode() -> str:
    mode = os.environ.get("TPO_ASSET_MODE", "local").strip().lower()
    return mode if mode in IMAGE_MODES else "local"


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
        return bool(relative) and (self.root / str(relative).strip("/")).exists()

    def relative_for(self, item) -> str:
        """Best relative path under public/images for a catalogue item, or ''."""
        candidate = self.index.get(getattr(item, "id", ""), "")
        if candidate and self.exists(candidate):
            return candidate
        category = getattr(item, "category", "")
        source_dir = getattr(item, "source_dir", "") or ""
        if source_dir:
            for frame in ("image1.jpg", "image1.png", "image2.jpg"):
                rel = f"{category}/{source_dir}/{frame}"
                if self.exists(rel):
                    return rel
        hotel_file = getattr(item, "hotel_file", "") or ""
        if hotel_file and self.exists(f"hotels/{hotel_file}"):
            return f"hotels/{hotel_file}"
        return ""

    def frames_for(self, item) -> list[str]:
        """Every local frame that genuinely belongs to this item, hero first."""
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
        if source_dir and asset_mode() == "remote":
            return f"{DALC_RAW}/{item.category}/{source_dir}/image1.jpg"
        relative = self.relative_for(item)
        if relative:
            return self.url_for_relative(relative)
        if source_dir:
            return f"{DALC_RAW}/{item.category}/{source_dir}/image1.jpg"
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
        relative = self.relative_for(item)
        if not relative:
            return ""
        parent = Path(relative).parent
        if parent == Path("."):
            return ""
        for name in ("menu.jpg", "menu.png", "menu.webp"):
            if self.exists(f"{parent.as_posix()}/{name}"):
                return self.url_for_relative(f"{parent.as_posix()}/{name}")
        return ""

    def fallback(self, category: str) -> str:
        return FALLBACKS.get(category, FALLBACKS["default"])

    def hero(self, category: str) -> str:
        return CATEGORY_HERO.get(category) or self.fallback(category)

    def destination(self, slug: str) -> str:
        return DESTINATION_IMAGE.get(slug, FALLBACKS["default"])

    def editorial(self, name: str) -> str:
        """Named editorial image under public/images/editorial when generated."""
        rel = f"editorial/{name}"
        return self.url_for_relative(rel) if self.exists(rel) else self.fallback("default")


resolver = MediaResolver()

