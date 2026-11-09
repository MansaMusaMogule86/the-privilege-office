"""Destination registry and service taxonomy.

Two versioned data files are the source of truth:

* ``geography.json`` – Country > Region/Emirate/Province > (District) > City > Area, plus tourism zones.
* ``taxonomy.json``  – service groups and categories with stable IDs, aliases, draft translations,
  country eligibility and safety/licensing flags.

This module validates both at import time, links the existing catalogue to the geography, and computes
an honest coverage status for every destination x service-group pair. Nothing here invents inventory:
a pair is only ever "live" when verified, bookable supply exists, and today none does.
"""
from __future__ import annotations

import json
import re
from collections import defaultdict
from dataclasses import dataclass, field
from functools import cached_property
from pathlib import Path

HERE = Path(__file__).resolve().parent

# Coverage vocabulary, in order of maturity. "unresearched" is the honest default.
COVERAGE_STATES = {
    "restricted": "Restricted — legal or policy review required before publication",
    "unavailable": "Not offered in this country",
    "unresearched": "Not yet researched",
    "researched": "Researched — no supplier records yet",
    "supplier_pending": "Reference entries exist — supplier not yet verified",
    "verified": "Supplier verified — not yet bookable",
    "live": "Verified and bookable",
}
COVERAGE_ORDER = list(COVERAGE_STATES)

# Legacy catalogue categories -> taxonomy group / primary category.
LEGACY_MAP: dict[str, tuple[str, str]] = {
    "restaurants": ("food", "food.restaurants"),
    "nightclubs": ("entertainment", "entertainment.clubs"),
    "beach_clubs": ("entertainment", "entertainment.beach-clubs"),
    "dining_entertainment": ("entertainment", "entertainment.shows"),
    "hotels": ("accommodation", "accommodation.hotels"),
    "villas": ("accommodation", "accommodation.villas"),
    "cars": ("transport", "transport.luxury-cars"),
    "chauffeurs": ("transport", "transport.chauffeur"),
    "flights": ("transport", "transport.flights"),
    "jets": ("air", "air.private-aviation"),
    "yachts": ("marine", "marine.yachts"),
    "water": ("marine", "marine.jet-skis"),
    "desert": ("desert", "desert.safari"),
    "air": ("air", "air.helicopter"),
    "wellness": ("wellness", "wellness.spas"),
    "culture": ("culture", "culture.heritage-sites"),
    "events": ("special", "special.business-events"),
    "business": ("business", "business.company-formation"),
}

# Which legacy collection page best serves a taxonomy group (used for "browse" links).
GROUP_COLLECTION = {
    "food": "restaurants", "entertainment": "nightclubs", "accommodation": "hotels", "transport": "cars",
    "air": "air", "marine": "yachts", "desert": "desert", "wellness": "wellness", "culture": "culture",
    "special": "events", "business": "business",
}

# Destination lifecycle. Market status is independent of supplier coverage (see COVERAGE_STATES).
STATUSES = {
    "live": "Live — open for requests",
    "coming_soon": "Coming soon — public preview with waitlist",
    "planned": "Planned — internal only, not public",
}
CONTENT_STATUSES = ("none", "draft", "reviewed")
OVERRIDE_FIELDS = ("status", "seo_title", "seo_description", "intro", "content_status", "image")
PAGE_TYPES = ("region", "city", "zone")

# Category landing pages under a destination: slug -> (title, taxonomy groups, legacy collections for items).
LANDINGS: dict[str, tuple[str, tuple[str, ...], tuple[str, ...]]] = {
    "stays": ("Stays", ("accommodation",), ("hotels", "villas")),
    "hotels": ("Hotels and resorts", ("accommodation",), ("hotels",)),
    "villas": ("Villas and private homes", ("accommodation",), ("villas",)),
    "experiences": ("Experiences", ("desert", "marine", "air", "adventure", "culture", "wellness", "sports", "local"),
                    ("water", "desert", "air", "wellness", "culture")),
    "yacht-rentals": ("Yacht rentals", ("marine",), ("yachts",)),
    "water-sports": ("Water sports", ("marine",), ("water",)),
    "desert-safaris": ("Desert safaris", ("desert",), ("desert",)),
    "restaurants": ("Restaurants", ("food",), ("restaurants",)),
    "nightlife": ("Nightlife and beach clubs", ("entertainment",), ("nightclubs", "beach_clubs", "dining_entertainment")),
    "transport": ("Transport", ("transport",), ("cars", "chauffeurs", "jets", "flights")),
    "car-rentals": ("Car rentals", ("transport",), ("cars",)),
    "chauffeurs": ("Chauffeurs and transfers", ("transport",), ("chauffeurs",)),
    "wellness": ("Wellness", ("wellness",), ("wellness",)),
    "culture": ("Culture", ("culture",), ("culture",)),
    "events": ("Events and celebrations", ("special",), ("events",)),
}
GROUP_LANDING = {"accommodation": "stays", "marine": "yacht-rentals", "desert": "desert-safaris", "food": "restaurants",
                 "entertainment": "nightlife", "transport": "transport", "wellness": "wellness", "culture": "culture",
                 "special": "events", "air": "experiences", "adventure": "experiences"}

COUNTRY_ALIASES = {"dubai": "ae", "united arab emirates": "ae", "uae": "ae", "morocco": "ma", "sri lanka": "lk"}

# Area strings used in the legacy catalogue -> Dubai area slugs.
DUBAI_AREA_HINTS = {
    "dubai marina": "dubai-marina", "difc": "difc", "downtown": "downtown-dubai", "burj khalifa": "downtown-dubai",
    "palm": "palm-jumeirah", "atlantis": "palm-jumeirah", "jumeirah beach residence": "jbr", "jbr": "jbr",
    "jumeirah": "jumeirah", "business bay": "business-bay", "bluewaters": "bluewaters",
    "garhoud": "dubai-creek", "dubai creek": "dubai-creek", "al seef": "al-seef", "deira": "deira",
    "bur dubai": "bur-dubai", "oud metha": "bur-dubai", "al barsha": "al-barsha", "dubai hills": "dubai-hills",
}


@dataclass
class Node:
    id: str
    type: str
    parent: str | None
    slug: str
    name: str
    data: dict
    children: list[Node] = field(default_factory=list)

    @property
    def restricted(self) -> bool:
        return bool(self.data.get("restricted"))

    def get(self, key, default=None):
        return self.data.get(key, default)


class RegistryError(ValueError):
    pass


class Registry:
    def __init__(self, geography: dict, taxonomy: dict):
        self._base_geography = geography
        self._taxonomy = taxonomy
        self.settings: dict[str, dict] = {}
        self.custom: list[dict] = []
        self._build(geography, taxonomy)

    def reload(self, settings: dict[str, dict] | None = None, custom: list[dict] | None = None) -> None:
        """Rebuild with office-desk overrides (status, SEO, content, image) and custom destinations.

        The JSON files stay the reviewed baseline; the office desk layers configuration on top, so a new
        destination can be launched without a code change. Invalid custom rows raise RegistryError.
        """
        self.settings = settings or {}
        self.custom = custom or []
        raw_nodes = [dict(node) for node in self._base_geography["nodes"]]
        known = {node["id"] for node in raw_nodes}
        for row in self.custom:
            if row["id"] in known:
                raise RegistryError(f"Custom destination {row['id']} collides with the registry")
            raw_nodes.append({key: value for key, value in row.items() if value not in (None, "")})
            known.add(row["id"])
        for node in raw_nodes:
            for field_name, value in self.settings.get(node["id"], {}).items():
                if field_name in OVERRIDE_FIELDS and value not in (None, ""):
                    node[field_name] = value
        self._build({**self._base_geography, "nodes": raw_nodes}, self._taxonomy)

    def _build(self, geography: dict, taxonomy: dict) -> None:
        self.__dict__.pop("placements", None)
        self.version = geography["version"]
        self.taxonomy_version = taxonomy["version"]
        self.source_note = geography.get("source_note", "")
        self.nodes: dict[str, Node] = {}
        for raw in geography["nodes"]:
            if raw["id"] in self.nodes:
                raise RegistryError(f"Duplicate destination id {raw['id']}")
            self.nodes[raw["id"]] = Node(raw["id"], raw["type"], raw.get("parent"), raw["slug"], raw["name"], raw)
        for node in self.nodes.values():
            if node.parent:
                if node.parent not in self.nodes:
                    raise RegistryError(f"{node.id} has unknown parent {node.parent}")
                self.nodes[node.parent].children.append(node)
        for node in self.nodes.values():
            slugs = [child.slug for child in node.children]
            if len(slugs) != len(set(slugs)):
                raise RegistryError(f"Duplicate child slug under {node.id}")
            if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", node.slug):
                raise RegistryError(f"Invalid slug {node.slug!r}")
        for node in self.nodes.values():
            if node.get("status", "live") not in STATUSES:
                raise RegistryError(f"{node.id} has unknown status {node.get('status')!r}")
            if node.get("content_status", "none") not in CONTENT_STATUSES:
                raise RegistryError(f"{node.id} has unknown content_status")
        self.countries = [node for node in self.nodes.values() if node.type == "country"]
        self.country_by_slug = {node.slug: node for node in self.countries}
        self.markets = [node for node in self.countries if self.status(node) == "live"]
        # Every page-bearing place needs a slug unique inside its country (URLs are /destinations/{country}/{slug}).
        self.place_by_slug: dict[tuple[str, str], Node] = {}
        for node in self.nodes.values():
            if node.type not in PAGE_TYPES or self.merged_into_parent(node):
                continue
            if node.slug in LANDINGS:
                raise RegistryError(f"Slug {node.slug!r} is reserved for category pages")
            key = (self.country_of(node).id, node.slug)
            if key in self.place_by_slug:
                raise RegistryError(f"Slug {node.slug!r} is used twice in {key[0]}")
            self.place_by_slug[key] = node
        self.previews: dict[str, Node] = {}
        for node in self.nodes.values():
            if self.status(node) == "coming_soon" and node.get("status") == "coming_soon":
                if node.slug in self.previews:
                    raise RegistryError(f"Coming-soon slug {node.slug!r} is used twice")
                self.previews[node.slug] = node

        self.groups: list[dict] = taxonomy["groups"]
        self.categories: dict[str, dict] = {}
        for group in self.groups:
            for child in group["children"]:
                if child["id"] in self.categories:
                    raise RegistryError(f"Duplicate category id {child['id']}")
                if not child["id"].startswith(group["id"] + "."):
                    raise RegistryError(f"Category {child['id']} is not namespaced under {group['id']}")
                self.categories[child["id"]] = {**child, "group": group["id"]}
        self.group_by_id = {group["id"]: group for group in self.groups}
        for legacy, (group_id, category_id) in LEGACY_MAP.items():
            if group_id not in self.group_by_id or category_id not in self.categories:
                raise RegistryError(f"Legacy mapping for {legacy} points at unknown taxonomy entries")

    # ------------------------------------------------------------------ hierarchy
    def ancestors(self, node: Node) -> list[Node]:
        chain = []
        current = node
        while current.parent:
            current = self.nodes[current.parent]
            chain.append(current)
        return list(reversed(chain))

    def country_of(self, node: Node) -> Node:
        chain = self.ancestors(node)
        return chain[0] if chain else node

    def region_of(self, node: Node) -> Node | None:
        for candidate in [*self.ancestors(node), node]:
            if candidate.type == "region":
                return candidate
        return None

    def is_restricted(self, node: Node) -> bool:
        return node.restricted or any(parent.restricted for parent in self.ancestors(node))

    def status(self, node: Node) -> str:
        """Own status, else the nearest ancestor's, else live.

        A destination can be launched (or previewed) before its country is: Bodrum can go live while Türkiye
        as a whole stays planned. Descendants without their own status inherit from the nearest ancestor.
        """
        for candidate in [node, *reversed(self.ancestors(node))]:
            if candidate.get("status"):
                return candidate.get("status")
        return "live"

    def is_public(self, node: Node) -> bool:
        return self.status(node) != "planned"

    def merged_into_parent(self, node: Node) -> bool:
        """A city that shares its parent's slug (Dubai in Dubai) is presented on the parent's page."""
        parent = self.nodes.get(node.parent) if node.parent else None
        return bool(node.type == "city" and parent and parent.type == "region" and parent.slug == node.slug)

    def url(self, node: Node) -> str | None:
        """Canonical public URL, or None for planned destinations."""
        status = self.status(node)
        if status == "planned":
            return None
        if status == "coming_soon":
            preview = node if node.get("status") == "coming_soon" else next(
                (n for n in reversed(self.ancestors(node)) if n.get("status") == "coming_soon"), None)
            return f"/coming-soon/{preview.slug}" if preview else None
        country = self.country_of(node)
        if node.type == "country":
            return f"/destinations/{node.slug}"
        if self.merged_into_parent(node):
            return self.url(self.nodes[node.parent])
        if node.type in PAGE_TYPES:
            return f"/destinations/{country.slug}/{node.slug}"
        parent_url = self.url(self.nodes[node.parent]) or ""
        return f"{parent_url}#{node.type}-{node.slug}"

    def resolve(self, country_slug: str, place_slug: str = "") -> Node | None:
        country = self.country_by_slug.get(country_slug)
        if not country or self.status(country) == "planned" and not place_slug:
            return None
        if not place_slug:
            return country
        node = self.place_by_slug.get((country.id, place_slug))
        return node if node and self.status(node) == "live" else None

    def legacy_city(self, country_slug: str, region_slug: str, city_slug: str) -> Node | None:
        """Old three-segment city URLs (/destinations/{country}/{region}/{city}) for permanent redirects."""
        region = self.resolve(country_slug, region_slug)
        if not region or region.type != "region":
            return None
        return next((c for c in region.children if c.type == "city" and c.slug == city_slug), None)

    def landings_for(self, node: Node) -> list[dict]:
        country = self.country_of(node)
        available = {group["id"] for group in self.groups_for(country)}
        out = []
        for slug, (title, groups, legacy) in LANDINGS.items():
            if not available.intersection(groups):
                continue
            items = [item for item in self.items_for(node) if item.category in legacy]
            out.append({"slug": slug, "title": title, "groups": groups, "legacy": legacy, "items": items,
                        "url": f"{self.url(node)}/{slug}"})
        return out

    def children_of(self, node: Node, node_type: str) -> list[Node]:
        return [child for child in node.children if child.type == node_type]

    def cities_in_district(self, district: Node) -> list[Node]:
        region = self.nodes[district.parent]
        return [city for city in self.children_of(region, "city") if city.get("district") == district.id]

    # ------------------------------------------------------------------ taxonomy
    def groups_for(self, country: Node) -> list[dict]:
        code = country.id
        out = []
        for group in self.groups:
            if code not in group.get("countries", [code]):
                continue
            children = [child for child in group["children"] if code in child.get("countries", [code])]
            if children:
                out.append({**group, "children": children})
        return out

    # ------------------------------------------------------------------ catalogue linkage
    @cached_property
    def placements(self) -> dict[str, list]:
        """Destination id -> catalogue items placed there (including descendants' items)."""
        from ..catalog import ALL

        direct: dict[str, list] = defaultdict(list)
        for item in ALL:
            node = self.locate(item)
            if node is not None:
                direct[node.id].append(item)
        rolled: dict[str, list] = defaultdict(list)
        for node_id, items in direct.items():
            node = self.nodes[node_id]
            for target in [node, *self.ancestors(node)]:
                rolled[target.id].extend(items)
        return rolled

    def locate(self, item) -> Node | None:
        """Best-effort placement of a legacy catalogue item. Returns None outside the three markets."""
        code = COUNTRY_ALIASES.get((item.country or "").strip().lower())
        if not code:
            return None
        if code == "ae":
            city = self.nodes["ae-dubai-dubai-city"]
            haystack = f"{item.area} {item.location}".lower()
            for hint, slug in DUBAI_AREA_HINTS.items():
                if hint in haystack:
                    return self.nodes.get(f"{city.id}-{slug}", city)
            return city
        haystack = _fold(f"{item.name} {item.location} {item.description}")
        country = self.nodes[code]
        rank = {"area": 0, "city": 0, "zone": 1, "region": 2}
        best, best_key = None, None
        for node in self.nodes.values():
            if node.type not in rank or self.country_of(node) is not country:
                continue
            for label in [node.name, *node.get("aliases", [])]:
                if re.search(rf"\b{re.escape(_fold(label))}\b", haystack):
                    key = (rank[node.type], -len(label))
                    if best_key is None or key < best_key:
                        best, best_key = node, key
        return best or country

    def items_for(self, node: Node) -> list:
        return self.placements.get(node.id, [])

    # ------------------------------------------------------------------ coverage
    def coverage(self, node: Node, group: dict) -> dict:
        country = self.country_of(node)
        items = [item for item in self.items_for(node)
                 if LEGACY_MAP.get(item.category, ("",))[0] == group["id"]]
        if self.is_restricted(node):
            state = "restricted"
        elif country.id not in group.get("countries", [country.id]):
            state = "unavailable"
        elif any(getattr(item, "bookable", False) for item in items):
            state = "live"
        elif any(item.verified for item in items):
            state = "verified"
        elif items:
            state = "supplier_pending"
        else:
            state = "unresearched"
        return {"state": state, "label": COVERAGE_STATES[state], "count": len(items), "items": items}

    def coverage_matrix(self) -> list[dict]:
        rows = []
        for node in self.nodes.values():
            if node.type not in ("country", "region", "city") or self.status(node) != "live":
                continue
            if self.merged_into_parent(node):
                continue
            row = {"node": node, "cells": {}}
            for group in self.groups:
                row["cells"][group["id"]] = self.coverage(node, group)["state"]
            rows.append(row)
        return rows

    # ------------------------------------------------------------------ indexability
    def editorial_slug(self, node: Node) -> str | None:
        """Editorial destination guides that already exist in app/content.py."""
        return {"ae-dubai": "dubai", "ma": "morocco", "lk": "sri-lanka"}.get(node.id)

    def indexable(self, node: Node) -> bool:
        """Index only pages with verified inventory or reviewed, substantial editorial content.

        Every live destination page is reachable and useful for navigation, but thin pages carry
        ``noindex, follow`` and stay out of the sitemap until they earn their place. Coming-soon previews
        follow the same rule; planned destinations are never public.
        """
        status = self.status(node)
        if status == "planned" or self.is_restricted(node):
            return False
        if node.get("content_status") == "reviewed":
            return True
        if status == "coming_soon":
            return False
        if self.editorial_slug(node) or (node.type == "country" and node in self.markets):
            return True
        return any(item.verified for item in self.items_for(node))


def _fold(text: str) -> str:
    """Lower-case and strip accents so 'Fès' matches 'Fes'."""
    import unicodedata

    return "".join(ch for ch in unicodedata.normalize("NFKD", text or "") if not unicodedata.combining(ch)).lower()


def _load(name: str) -> dict:
    return json.loads((HERE / name).read_text(encoding="utf-8"))


REGISTRY = Registry(_load("geography.json"), _load("taxonomy.json"))
