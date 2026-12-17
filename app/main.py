"""The Privilege Office: private concierge enquiry platform.

Server-rendered FastAPI application. No claim of live booking is made anywhere until a
verified supplier integration exists; the interface keeps enquiry, quotation and
confirmation distinct at every step.
"""
from __future__ import annotations

import json
import os
import re
import sqlite3
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, quote, urlencode
from xml.sax.saxutils import escape as xml_escape

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, EmailStr, Field, field_validator

from . import concierge, content, reference_data, security, store
from .catalog import (
    ALL,
    AVIATION_PICKS,
    BY_ID,
    CATEGORY_ITEMS,
    CATEGORY_LABELS,
    COUNTS,
    EDITOR_PICKS,
    EXPERIENCE_PICKS,
    GROUPS,
    HOME_FEATURED,
    STAY_PICKS,
    YACHT_PICKS,
    facet_options,
    featured,
    menu_hint,
    query_items,
    search_items,
    world_groups,
)
from .integrations import travelpayouts
from .media import HERO_IMAGE, MEDIA_ROOT, resolver
from .registry import CONTENT_STATUSES, GROUP_LANDING, LANDINGS, REGISTRY, RegistryError
from .registry import PAGE_TYPES as PLACE_PAGE_TYPES
from .registry import STATUSES as REGISTRY_STATUSES
from .taxonomy import CATEGORIES, FILTER_FIELDS, SORTS, WORLDS

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = store.DB_PATH
SITE_NAME = "The Privilege Office"
CONTACT_EMAIL = "bookings@theprivilegeoffice.com"

app = FastAPI(title=SITE_NAME, version="2.0.0", docs_url=None, redoc_url=None)
app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")
app.mount("/media", StaticFiles(directory=MEDIA_ROOT), name="media")
views = Jinja2Templates(directory=ROOT / "templates")
views.env.filters["money"] = lambda value: f"{value:,}" if isinstance(value, (int, float)) else value
VENUE_CATEGORIES = {"restaurants", "nightclubs", "beach_clubs", "dining_entertainment", "hotels"}


def maps_links(item) -> dict | None:
    """Google Maps links for a physical venue, found by name and area (the imported coordinates are approximate,
    so Google resolves the actual place). None for services without a fixed address."""
    if getattr(item, "category", "") not in VENUE_CATEGORIES:
        return None
    kind = {"restaurants": "restaurant", "nightclubs": "nightclub", "beach_clubs": "beach club",
            "dining_entertainment": "restaurant", "hotels": "hotel"}[item.category]
    name = item.name if kind.split()[-1] in item.name.lower() or "lounge" in item.name.lower() else f"{item.name} {kind}"
    parts: list[str] = []
    for part in (name, item.location, "Dubai" if item.country in ("Dubai", "United Arab Emirates") else "",
                 "United Arab Emirates" if item.country in ("Dubai", "United Arab Emirates") else item.country):
        part = (part or "").strip()
        if part and part.lower() not in {p.lower() for p in parts}:
            parts.append(part)
    query = quote(", ".join(parts))
    return {"directions": f"https://www.google.com/maps/dir/?api=1&destination={query}",
            "view": f"https://www.google.com/maps/search/?api=1&query={query}"}


views.env.globals.update(
    maps_links=maps_links,
    media=resolver,
    categories=CATEGORIES,
    category_labels=CATEGORY_LABELS,
    filter_fields=FILTER_FIELDS,
    worlds=WORLDS,
    menu_hint=menu_hint,
    query_items=query_items,
    search_items=search_items,
    featured=featured,
    facet_options=facet_options,
    asset_mode=os.environ.get("TPO_ASSET_MODE", "local"),
)

NAV = [
    {"label": "Home", "url": "/", "key": "home", "mega": ""},
    {"label": "Destinations", "url": "/destinations", "key": "destinations", "mega": "destinations"},
    {"label": "Experiences", "url": "/experiences", "key": "experiences", "mega": "experiences"},
    {"label": "Stays", "url": "/stays", "key": "stays", "mega": "stays"},
    {"label": "Transport", "url": "/transport", "key": "transport", "mega": "transport"},
    {"label": "Concierge", "url": "/concierge", "key": "concierge", "mega": "concierge"},
    {"label": "About", "url": "/about", "key": "about", "mega": ""},
    {"label": "Contact", "url": "/contact", "key": "contact", "mega": ""},
]

MEGA_LINKS = {
    "experiences": [
        {"label": "Dining & nightlife", "url": "/nightlife"},
        {"label": "Restaurants", "url": "/collections/restaurants"},
        {"label": "Beach clubs", "url": "/collections/beach_clubs"},
        {"label": "Events & celebrations", "url": "/collections/events"},
        {"label": "All services", "url": "/services"},
    ],
    "stays": [
        {"label": "Hotels & resorts", "url": "/collections/hotels"},
        {"label": "Private villas", "url": "/collections/villas"},
        {"label": "Request a residence", "url": "/request?category=villas"},
    ],
    "transport": [
        {"label": "Flight planning", "url": "/flights"},
        {"label": "Private aviation", "url": "/private-jets"},
        {"label": "Yachts & charters", "url": "/collections/yachts"},
        {"label": "Chauffeur & transfers", "url": "/collections/chauffeurs"},
    ],
    "concierge": [
        {"label": "Private concierge desk", "url": "/concierge"},
        {"label": "Visas & passports", "url": "/visas"},
        {"label": "Passport atlas", "url": "/passport-atlas"},
        {"label": "Business services", "url": "/business"},
        {"label": "Membership", "url": "/membership"},
        {"label": "Track a request", "url": "/request-status"},
    ],
    "destinations": [],
}

# Editorial destination guides that moved into the registry hierarchy.
LEGACY_DESTINATION_REDIRECTS = {"dubai": "/destinations/uae/dubai"}
MARKET_IMAGES = {"ae": "dubai", "ma": "morocco", "lk": "sri-lanka"}
MARKET_LINES = {"ae": "Seven emirates", "ma": "Twelve regions", "lk": "Nine provinces"}

# Destination options for enquiry forms (stored verbatim on the enquiry; keep stable for the office filters).
REQUEST_DESTINATIONS = ["Dubai", "Other UAE Emirates", "Morocco", "Sri Lanka", "Coming-soon destination",
                        "Other destination"]


def market_cards() -> list[dict]:
    """The live markets, for navigation, the home hero and the destination directory."""
    cards = []
    for node in REGISTRY.markets:
        editorial = content.DESTINATION_BY_SLUG.get(MARKET_IMAGES.get(node.id, ""), {})
        cards.append({"slug": node.slug, "url": REGISTRY.url(node), "name": node.name,
                      "region": MARKET_LINES.get(node.id, node.get("continent", "")),
                      "caption": node.get("intro") or editorial.get("caption", ""),
                      "status": STATUS_LABELS_SHORT[REGISTRY.status(node)],
                      "image": node.get("image") or resolver.destination_image(node.slug)
                      or editorial.get("image", "/static/img/editorial-trust.jpg")})
    return cards


STATUS_LABELS_SHORT = {"live": "Live", "coming_soon": "Coming soon", "planned": "Planned"}

FOOTER_LINKS = [
    {"title": "Discover", "links": [
        {"label": "Travel & stays", "url": "/travel"},
        {"label": "Experiences", "url": "/experiences"},
        {"label": "Dining & nightlife", "url": "/nightlife"},
        {"label": "Global mobility", "url": "/visas"},
        {"label": "The Journal", "url": "/journal"},
    ]},
    {"title": "The office", "links": [
        {"label": "Private concierge", "url": "/concierge"},
        {"label": "Membership", "url": "/membership"},
        {"label": "Destinations", "url": "/destinations"},
        {"label": "Our philosophy", "url": "/about"},
        {"label": "How it works", "url": "/how-it-works"},
        {"label": "Make a request", "url": "/request"},
    ]},
    {"title": "Support", "links": [
        {"label": "Contact", "url": "/contact"},
        {"label": "Questions", "url": "/faq"},
        {"label": "Request status", "url": "/request-status"},
        {"label": "All services", "url": "/services"},
        {"label": "Partner with us", "url": "/partners"},
    ]},
]


NOINDEX_PATHS = {"/search", "/request-status"}


STAY_CATEGORIES = ("hotels", "villas")
TRANSPORT_CATEGORIES = ("cars", "chauffeurs", "jets", "flights", "yachts")


def base_url() -> str:
    return os.environ.get("TPO_SITE_URL", "https://theprivilegeoffice.com").rstrip("/")


def render(request: Request, view: str, **context: Any):
    """Render a page with the shared shell context."""
    canonical = context.pop("canonical", str(request.url).split("?")[0])
    data: dict[str, Any] = {
        "request": request,
        "brand": SITE_NAME,
        "nav": NAV,
        "mega_links": MEGA_LINKS,
        "countries": market_cards(),
        "request_destinations": REQUEST_DESTINATIONS,
        "coming_soon_count": len(REGISTRY.previews),
        "search_console_token": os.environ.get("TPO_SEARCH_CONSOLE_TOKEN", "").strip(),
        "groups": GROUPS,
        "worlds": WORLDS,
        "categories": CATEGORIES,
        "category_labels": CATEGORY_LABELS,
        "footer_links": FOOTER_LINKS,
        "year": datetime.now().year,
        "active": "",
        "breadcrumbs": [],
        "canonical": canonical,
        "site_url": base_url(),
        "contact_email": CONTACT_EMAIL,
        "title": f"{SITE_NAME} | Privately arranged",
        "description": "A private concierge for travel, luxury experiences, reservations, mobility and "
                       "business services across the UAE, Morocco and Sri Lanka.",
        "og_type": "website",
        "structured_data": [],
        "mega_groups": {
            "experiences": world_groups("experiences"),
            "stays": [group for group in GROUPS if group["slug"] in STAY_CATEGORIES],
            "transport": [group for group in GROUPS if group["slug"] in TRANSPORT_CATEGORIES],
            "concierge": world_groups("business"),
        },
        "concierge_status": concierge.provider_status(),
        "counts": COUNTS,
        "robots": "index, follow, max-image-preview:large",
    }
    # Parameterised views (filters, sorts, internal search, prefilled forms) are not indexed: the canonical
    # URL already points at the clean path, and empty filter combinations must never compete in search.
    if request.url.query and "robots" not in context:
        data["robots"] = "noindex, follow"
    if request.url.path in NOINDEX_PATHS or request.url.path.startswith("/office"):
        data["robots"] = "noindex, nofollow" if request.url.path.startswith("/office") else "noindex, follow"
    data.update(context)
    response = views.TemplateResponse(request, view, data)
    security.apply_security_headers(response)
    return response


def breadcrumbs(*items: tuple[str, str]) -> list[dict]:
    """Build a breadcrumb trail of (label, url) pairs; the last item usually has no url."""
    return [{"label": label, "url": url} for label, url in items]


def organisation_schema() -> dict:
    return {
        "@context": "https://schema.org",
        "@type": "Organization",
        "name": SITE_NAME,
        "url": base_url(),
        "logo": f"{base_url()}/static/img/privilege-logo-original.png",
        "email": CONTACT_EMAIL,
        "areaServed": ["AE", "LK", "MA"],
        "description": "Private concierge, travel, mobility and business services arranged by request.",
    }


def breadcrumb_schema(trail: list[dict]) -> dict:
    return {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": index + 1, "name": entry["label"],
             "item": f"{base_url()}{entry['url']}" if entry.get("url") else None}
            for index, entry in enumerate(trail)
        ],
    }


@app.get("/", response_class=HTMLResponse)
def home(request: Request):
    return render(
        request, "home.html",
        active="home",
        title=f"{SITE_NAME} | Everything, exceptionally arranged",
        description="A private office for stays, experiences, yachts, aviation and transport across the UAE, "
                    "Morocco and Sri Lanka. Every request reviewed by a person.",
        hero_image=HERO_IMAGE,
        featured_dining=HOME_FEATURED,
        editor_picks=EDITOR_PICKS,
        aviation_picks=AVIATION_PICKS,
        yacht_picks=YACHT_PICKS,
        stay_picks=STAY_PICKS,
        experience_picks=EXPERIENCE_PICKS,
        editorials=content.JOURNAL[:3],
        trust=content.TRUST,
        membership=content.MEMBERSHIP,
        faq=content.FAQ,
        structured_data=[organisation_schema()],
    )


@app.get("/travel", response_class=HTMLResponse)
def travel(request: Request):
    return render(request, "hub.html", active="travel", page_key="travel",
                  title=f"Travel | {SITE_NAME}",
                  description="Flights, private aviation, hotels, villas, vehicles, chauffeurs and yacht "
                              "charters, coordinated by one private office.",
                  page_title="Travel, privately arranged",
                  page_intro="From your first flight to the last transfer, one office oversees every detail.",
                  cards=world_groups("travel"), hero_image=resolver.hero("jets"),
                  breadcrumbs=breadcrumbs(("Home", "/"), ("Travel", "")))


@app.get("/stays", response_class=HTMLResponse)
def stays(request: Request):
    return render(request, "hub.html", active="stays", page_key="stays",
                  title=f"Stays | {SITE_NAME}",
                  description="Hotels, resorts, private villas, riads and residences, requested against your dates "
                              "and confirmed by the property before anything is committed.",
                  page_title="Stays, privately arranged",
                  page_intro="Suites, villas and residences requested for your dates and party, confirmed in writing.",
                  cards=[group for group in GROUPS if group["slug"] in STAY_CATEGORIES],
                  hero_image=resolver.hero("villas"),
                  breadcrumbs=breadcrumbs(("Home", "/"), ("Stays", "")))


@app.get("/transport", response_class=HTMLResponse)
def transport(request: Request):
    return render(request, "hub.html", active="transport", page_key="transport",
                  title=f"Transport | {SITE_NAME}",
                  description="Car rentals, chauffeurs, airport transfers, private aviation, flights and yacht "
                              "charters, coordinated by one office.",
                  page_title="Every journey, accounted for",
                  page_intro="From the airport kerb to the marina berth, one office holds the timings.",
                  cards=[group for group in GROUPS if group["slug"] in TRANSPORT_CATEGORIES],
                  # Dubai road context, so the hero never repeats the first category card's photo.
                  hero_image=resolver.category_image("transport") or resolver.hero("cars"),
                  hero_alt="Sheikh Zayed Road, Dubai",
                  offers=featured("yachts", 3) + featured("cars", 3),
                  offers_title="Yachts and cars to request",
                  breadcrumbs=breadcrumbs(("Home", "/"), ("Transport", "")))


@app.get("/experiences", response_class=HTMLResponse)
def experiences(request: Request):
    return render(request, "hub.html", active="experiences", page_key="experiences",
                  title=f"Experiences | {SITE_NAME}",
                  description="Desert, water, aerial, wellness, cultural and event experiences arranged "
                              "privately across Dubai and beyond.",
                  page_title="The art of experiencing more",
                  page_intro="The spectacular and the unexpected, thoughtfully brought together.",
                  cards=world_groups("experiences"), hero_image=resolver.hero("desert"),
                  breadcrumbs=breadcrumbs(("Home", "/"), ("Experiences", "")))


@app.get("/nightlife", response_class=HTMLResponse)
def nightlife(request: Request):
    return render(request, "hub.html", active="dining", page_key="dining",
                  title=f"Dining & Nightlife | {SITE_NAME}",
                  description="Restaurants, beach clubs, nightlife and dinner shows: tables requested, "
                              "confirmed and coordinated by our office.",
                  page_title="An evening worth remembering",
                  page_intro="Curated dining, coastal afternoons and after-dark addresses.",
                  cards=world_groups("dining"), hero_image=resolver.hero("restaurants"),
                  breadcrumbs=breadcrumbs(("Home", "/"), ("Dining & Nightlife", "")))


@app.get("/business", response_class=HTMLResponse)
def business_hub(request: Request):
    return render(request, "hub.html", active="business", page_key="business",
                  title=f"Business Services | {SITE_NAME}",
                  description="Company formation, free-zone setup, residency administration and corporate "
                              "concierge coordination in the UAE.",
                  page_title="A private office for business",
                  page_intro="Formation, residency and corporate coordination with licensed advisers.",
                  cards=world_groups("business"), hero_image=resolver.hero("business"),
                  breadcrumbs=breadcrumbs(("Home", "/"), ("Business Services", "")))


@app.get("/destinations", response_class=HTMLResponse)
def destinations(request: Request):
    markets = []
    for node in REGISTRY.markets:
        regions = REGISTRY.children_of(node, "region")
        markets.append({
            "node": node, "url": REGISTRY.url(node), "label": node.get("region_label", "Region"),
            "regions": [{"name": r.name, "url": REGISTRY.url(r)} for r in regions],
            "places": sum(len([c for c in REGISTRY.children_of(r, "city") if not REGISTRY.merged_into_parent(c)])
                          for r in regions),
            "item_count": len(REGISTRY.items_for(node))})
    previews = _preview_cards()
    continents: dict[str, list] = {}
    for card in previews:
        continents.setdefault(card["continent"], []).append(card)
    return render(request, "destinations.html", active="destinations", markets=markets, continents=continents,
                  title=f"Destinations | {SITE_NAME}",
                  description="The United Arab Emirates, Morocco and Sri Lanka — every emirate, region and "
                              "province — plus the destinations we are preparing next.",
                  breadcrumbs=breadcrumbs(("Home", "/"), ("Destinations", "")))


DESTINATION_TYPE_LABELS = {"country": "Country", "region": "Region", "district": "District", "city": "City",
                           "area": "Area", "zone": "Destination"}


def _preview_cards() -> list[dict]:
    order = ["Europe", "Asia", "Indian Ocean & Africa", "Americas"]
    cards = []
    for node in REGISTRY.previews.values():
        country = REGISTRY.country_of(node)
        cards.append({"node": node, "name": node.name, "url": REGISTRY.url(node),
                      "country": country.name if country is not node else "",
                      "continent": node.get("continent", "Elsewhere"), "summary": node.get("summary", ""),
                      "image": node.get("image") or destination_photo(node)})
    cards.sort(key=lambda c: (order.index(c["continent"]) if c["continent"] in order else 99, c["name"]))
    return cards


def _request_destination(node) -> str:
    """Map a registry node onto the enquiry form's destination options."""
    if REGISTRY.status(node) == "coming_soon":
        return "Coming-soon destination"
    country = REGISTRY.country_of(node)
    if country.id == "ae":
        region = REGISTRY.region_of(node)
        return "Dubai" if region is None or region.id == "ae-dubai" else "Other UAE Emirates"
    return {"lk": "Sri Lanka", "ma": "Morocco"}.get(country.id, "Other destination")


def _collection_destination(node) -> str:
    """The legacy catalogue's country value used by /collections filters."""
    return {"ae": "Dubai", "lk": "Sri Lanka", "ma": "Morocco"}.get(REGISTRY.country_of(node).id, "")


def destination_photo(node) -> str:
    """Owner photography from public/images/destinations/<country>/<place>/hero.*, or ''.

    Coming-soon places fall back to their country's image. A live place never does: a photo of the Atlas
    mountains on the Dakhla page would present one place as another.
    """
    country = REGISTRY.country_of(node)
    if node is country:
        return resolver.destination_image(country.slug)
    own = resolver.destination_image(country.slug, node.slug)
    if own or REGISTRY.status(node) == "live":
        return own
    return resolver.destination_image(country.slug)


def _region_label(node) -> str:
    return REGISTRY.country_of(node).get("region_label", "Region")


def _destination_trail(node, *extra):
    chain = [parent for parent in REGISTRY.ancestors(node) if REGISTRY.url(parent)]
    return breadcrumbs(("Home", "/"), ("Destinations", "/destinations"),
                       *[(parent.name, REGISTRY.url(parent)) for parent in chain], *extra)


def render_destination(request: Request, node):
    country = REGISTRY.country_of(node)
    trail = _destination_trail(node, (node.name, ""))
    editorial_slug = REGISTRY.editorial_slug(node)
    editorial = content.DESTINATION_BY_SLUG.get(editorial_slug) if editorial_slug else None
    restricted = REGISTRY.is_restricted(node)
    service_groups = []
    for group in REGISTRY.groups_for(country):
        if group["id"] == "audience":
            continue
        cov = REGISTRY.coverage(node, group)
        landing = GROUP_LANDING.get(group["id"])
        service_groups.append({"group": group, "coverage": cov, "image": resolver.category_image(group["id"]),
                               "landing": f"{REGISTRY.url(node)}/{landing}" if landing and cov["count"] else ""})
    items = REGISTRY.items_for(node)
    merged = [c for c in node.children if REGISTRY.merged_into_parent(c)]
    if node.type == "country":
        children = {"regions": REGISTRY.children_of(node, "region")}
    elif node.type == "region":
        children = {"cities": [c for c in REGISTRY.children_of(node, "city") if c not in merged],
                    "districts": REGISTRY.children_of(node, "district"),
                    "zones": REGISTRY.children_of(node, "zone"),
                    "areas": [a for city in merged for a in REGISTRY.children_of(city, "area")]}
    else:
        children = {"areas": REGISTRY.children_of(node, "area")}
    parent = REGISTRY.nodes.get(node.parent) if node.parent else None
    siblings = [sibling for sibling in (parent.children if parent else REGISTRY.markets)
                if sibling.type == node.type and sibling.id != node.id and REGISTRY.url(sibling)
                and not REGISTRY.merged_into_parent(sibling)][:8]
    indexable = REGISTRY.indexable(node)
    structured = [breadcrumb_schema(trail)]
    intro = node.get("intro") or (editorial["intro"] if editorial else "")
    if indexable:
        place = {"@context": "https://schema.org", "@type": "TouristDestination", "name": node.name,
                 "url": f"{base_url()}{REGISTRY.url(node)}"}
        if parent:
            place["containedInPlace"] = {"@type": "Place", "name": parent.name}
        if intro:
            place["description"] = intro
        structured.append(place)
    type_label = _region_label(node) if node.type == "region" else DESTINATION_TYPE_LABELS[node.type]
    description = node.get("seo_description") or intro or (
        f"{node.name}, {country.name}: what the office can arrange, reference entries and private requests. "
        f"Availability is always confirmed by the supplier.")
    title = node.get("seo_title") or (
        f"{node.name}{'' if node.type == 'country' else ', ' + country.name} | {SITE_NAME}")
    hero = node.get("image") or destination_photo(node) or (editorial["image"] if editorial else None)
    return render(request, "destination_node.html", active="destinations", node=node, country=country,
                  editorial=editorial, intro=intro, hero=hero, restricted=restricted,
                  service_groups=service_groups, landings=[entry for entry in REGISTRY.landings_for(node)
                                                         if entry["items"]],
                  items=items[:9], item_total=len(items), children=children, siblings=siblings,
                  registry=REGISTRY, type_label=type_label, indexable=indexable,
                  robots="index, follow, max-image-preview:large" if indexable else "noindex, follow",
                  request_destination=_request_destination(node),
                  collection_destination=_collection_destination(node),
                  canonical=f"{base_url()}{REGISTRY.url(node)}", og_image=hero, title=title,
                  description=description, breadcrumbs=trail, structured_data=structured)


LANDING_PRIMARY_CATEGORY = {"hotels": "hotels", "villas": "villas", "yacht-rentals": "yachts",
                            "water-sports": "jet-skis", "desert-safaris": "safari", "restaurants": "restaurants",
                            "nightlife": "clubs", "car-rentals": "luxury-cars", "chauffeurs": "chauffeur"}


def render_landing(request: Request, node, slug: str):
    title_text, groups, legacy = LANDINGS[slug]
    landing = next((entry for entry in REGISTRY.landings_for(node) if entry["slug"] == slug), None)
    if landing is None:
        raise HTTPException(404)
    country = REGISTRY.country_of(node)
    items = landing["items"]
    trail = _destination_trail(node, (node.name, REGISTRY.url(node)), (title_text, ""))
    group_entries = [REGISTRY.group_by_id[g] for g in groups if g in REGISTRY.group_by_id]
    primary_category = LANDING_PRIMARY_CATEGORY.get(slug, "")
    place_path = country.slug if node is country else f"{country.slug}/{node.slug}"
    specific = resolver.first_image(f"destinations/{place_path}/{slug}")
    hero_image = resolver.url_for_relative(specific) if specific else resolver.category_image(groups[0], primary_category)
    indexable = any(item.verified for item in items)
    return render(request, "destination_landing.html", active="destinations", node=node, country=country,
                  landing=landing, title_text=title_text, items=items, group_entries=group_entries,
                  hero_image=hero_image,
                  registry=REGISTRY, request_destination=_request_destination(node),
                  collection_destination=_collection_destination(node),
                  robots="index, follow, max-image-preview:large" if indexable else "noindex, follow",
                  canonical=f"{base_url()}{landing['url']}",
                  title=f"{title_text} in {node.name} | {SITE_NAME}",
                  description=f"{title_text} in {node.name}, {country.name}: reference entries and private "
                              f"requests. Availability and terms are confirmed by each supplier.",
                  breadcrumbs=trail, structured_data=[breadcrumb_schema(trail)])


@app.get("/destinations/{slug}", response_class=HTMLResponse)
def destination(request: Request, slug: str):
    if slug in LEGACY_DESTINATION_REDIRECTS:
        return RedirectResponse(LEGACY_DESTINATION_REDIRECTS[slug], status_code=301)
    node = REGISTRY.resolve(slug)
    if not node:
        preview = REGISTRY.previews.get(slug)
        if preview:
            return RedirectResponse(REGISTRY.url(preview), status_code=302)
        raise HTTPException(404)
    if REGISTRY.status(node) == "coming_soon":
        return RedirectResponse(REGISTRY.url(node), status_code=302)
    return render_destination(request, node)


@app.get("/destinations/{country}/{place}", response_class=HTMLResponse)
def destination_place(request: Request, country: str, place: str):
    node = REGISTRY.resolve(country, place)
    if not node and place in LANDINGS:
        market = REGISTRY.resolve(country)
        if market and REGISTRY.status(market) == "live":
            return render_landing(request, market, place)
    if not node:
        raise HTTPException(404)
    return render_destination(request, node)


@app.get("/destinations/{country}/{place}/{third}", response_class=HTMLResponse)
def destination_landing(request: Request, country: str, place: str, third: str):
    if third in LANDINGS:
        node = REGISTRY.resolve(country, place)
        if node:
            return render_landing(request, node, third)
    legacy = REGISTRY.legacy_city(country, place, third)   # old /{country}/{region}/{city} URLs
    if legacy and REGISTRY.url(legacy):
        return RedirectResponse(REGISTRY.url(legacy), status_code=301)
    raise HTTPException(404)


# ---------------------------------------------------------------------------
# Coming-soon previews and waitlist
# ---------------------------------------------------------------------------
@app.get("/coming-soon", response_class=HTMLResponse)
def coming_soon_index(request: Request):
    return RedirectResponse("/destinations#coming-soon", status_code=302)


@app.get("/coming-soon/{slug}", response_class=HTMLResponse)
def coming_soon(request: Request, slug: str):
    node = REGISTRY.previews.get(slug)
    if not node:
        # A destination that has since gone live keeps working from its old preview URL.
        live = next((n for n in REGISTRY.nodes.values()
                     if n.slug == slug and n.type in ("country", *PLACE_PAGE_TYPES) and REGISTRY.status(n) == "live"
                     and n.get("summary")), None)
        if live and REGISTRY.url(live):
            return RedirectResponse(REGISTRY.url(live), status_code=301)
        raise HTTPException(404)
    country = REGISTRY.country_of(node)
    trail = breadcrumbs(("Home", "/"), ("Destinations", "/destinations"), ("Coming soon", "/destinations#coming-soon"),
                        (node.name, ""))
    anticipated = [REGISTRY.group_by_id[g] for g in node.get("anticipated", []) if g in REGISTRY.group_by_id]
    others = [card for card in _preview_cards() if card["node"] is not node][:6]
    indexable = REGISTRY.indexable(node)
    return render(request, "coming_soon.html", active="destinations", node=node, country=country,
                  anticipated=anticipated, others=others, joined=request.query_params.get("joined") == "1",
                  hero_image=node.get("image") or destination_photo(node),
                  robots="index, follow" if indexable else "noindex, follow",
                  canonical=f"{base_url()}{REGISTRY.url(node)}",
                  title=node.get("seo_title") or f"{node.name} — coming soon | {SITE_NAME}",
                  description=node.get("seo_description") or
                  f"{node.get('summary', node.name)} The Privilege Office is preparing services here; join the "
                  "waitlist to hear first.",
                  breadcrumbs=trail, structured_data=[breadcrumb_schema(trail)])


class WaitlistSignup(BaseModel):
    email: EmailStr
    destination: str = Field(min_length=1, max_length=80)
    name: str = Field(default="", max_length=140)
    interests: list[str] = Field(default_factory=list, max_length=20)
    consent: bool = False
    website: str = Field(default="", max_length=200)


@app.post("/api/waitlist")
def join_waitlist(request: Request, payload: WaitlistSignup):
    if not security.origin_allowed(request):
        return JSONResponse({"error": "Invalid request origin."}, status_code=403)
    if payload.website:
        return JSONResponse({"ok": True}, status_code=202)
    if not payload.consent:
        raise HTTPException(422, "Consent is required.")
    node = REGISTRY.previews.get(payload.destination)
    if not node:
        raise HTTPException(404, "Unknown destination.")
    if not security.rate_limit(f"waitlist-{security.client_ip(request)}",
                               limit=security.env_limit("TPO_LIMIT_WAITLIST", 10),
                               window=security.env_limit("TPO_LIMIT_WINDOW_SECONDS", 900)):
        raise HTTPException(429, "Too many requests.")
    interests = [g for g in payload.interests if g in REGISTRY.group_by_id][:20]
    created = store.add_waitlist(node.id, str(payload.email), payload.name.strip(), interests)
    return {"ok": True, "already_registered": not created,
            "message": f"You are on the list for {node.name}. We will write only when there is something real "
                       "to tell you."}


@app.post("/coming-soon/{slug}/waitlist")
async def join_waitlist_form(request: Request, slug: str):
    """No-JavaScript fallback for the waitlist form."""
    node = REGISTRY.previews.get(slug)
    if not node:
        raise HTTPException(404)
    if not security.origin_allowed(request):
        raise HTTPException(403)
    form = parse_qs((await request.body()).decode("utf-8", "replace"))
    first = {key: values[0] for key, values in form.items()}
    if first.get("website"):
        return RedirectResponse(f"{REGISTRY.url(node)}?joined=1", status_code=303)
    try:
        signup = WaitlistSignup(email=first.get("email", ""), destination=slug, name=first.get("name", ""),
                                interests=form.get("interests", []), consent=first.get("consent") == "on")
    except ValueError:
        return RedirectResponse(f"{REGISTRY.url(node)}?error=email#waitlist", status_code=303)
    if not signup.consent:
        return RedirectResponse(f"{REGISTRY.url(node)}?error=consent#waitlist", status_code=303)
    if not security.rate_limit(f"waitlist-{security.client_ip(request)}",
                               limit=security.env_limit("TPO_LIMIT_WAITLIST", 10),
                               window=security.env_limit("TPO_LIMIT_WINDOW_SECONDS", 900)):
        raise HTTPException(429, "Too many requests.")
    store.add_waitlist(node.id, str(signup.email), signup.name.strip(),
                       [g for g in signup.interests if g in REGISTRY.group_by_id])
    return RedirectResponse(f"{REGISTRY.url(node)}?joined=1#waitlist", status_code=303)


@app.get("/api/destinations")
def api_destinations():
    """The public registry: hierarchy, slugs and URLs. Coverage detail stays in the office desk."""
    return {
        "version": REGISTRY.version,
        "taxonomy_version": REGISTRY.taxonomy_version,
        "destinations": [
            {"id": node.id, "type": node.type, "parent": node.parent, "name": node.name, "slug": node.slug,
             "url": REGISTRY.url(node), "iso_3166_2": node.get("iso_3166_2"),
             "indexable": REGISTRY.indexable(node), "restricted": REGISTRY.is_restricted(node)}
            for node in REGISTRY.nodes.values()
        ],
    }


@app.get("/api/taxonomy")
def api_taxonomy():
    return {"version": REGISTRY.taxonomy_version,
            "groups": [{"id": group["id"], "name": group["name"], "countries": group.get("countries"),
                        "categories": [{key: value for key, value in child.items() if key != "legacy"}
                                       for child in group["children"]]}
                       for group in REGISTRY.groups]}


def _listing_context(request: Request, category: str = "") -> dict:
    params = request.query_params
    # `destination` is handled as its own parameter, so it must not also be treated as a facet.
    active_filters = {
        field: params.get(field, "").strip()
        for field in FILTER_FIELDS
        if field != "destination" and params.get(field, "").strip()
    }
    destination = params.get("destination", "All").strip() or "All"
    search = params.get("q", "").strip()[:120]
    sort = params.get("sort", "curated").strip()
    if sort not in SORTS:
        sort = "curated"
    try:
        page = max(1, int(params.get("page", 1)))
    except ValueError:
        page = 1
    per_page = 24
    results = query_items(category=category, destination=destination, search=search,
                          filters=active_filters, sort=sort)
    total_pages = max(1, (len(results) + per_page - 1) // per_page)
    page = min(page, total_pages)
    window = results[(page - 1) * per_page: page * per_page]
    facet_fields = CATEGORIES[category]["filters"] if category else ["destination"]
    facets = [
        {"field": field, "label": FILTER_FIELDS.get(field, field.title()),
         "options": facet_options(category, field)}
        for field in facet_fields
    ]
    carry = {key: value for key, value in params.items() if key != "page" and value}
    return {
        "items": window, "total": len(results), "page": page, "total_pages": total_pages,
        "active_filters": active_filters, "facets": [f for f in facets if f["options"]],
        "current_category": category, "current_destination": destination, "query": search,
        "sort": sort, "sorts": SORTS, "query_base": urlencode(carry),
    }


@app.get("/explore", response_class=HTMLResponse)
def explore(request: Request):
    category = request.query_params.get("category", "").strip()
    if category and category not in CATEGORY_LABELS:
        raise HTTPException(404)
    context = _listing_context(request, category)
    if category:
        meta = CATEGORIES[category]
        title = f"{meta['name']} | {SITE_NAME}"
        page_title = meta["name"]
        page_intro = meta["intro"]
    else:
        title = f"Explore every service | {SITE_NAME}"
        page_title = "Everything we arrange"
        page_intro = "Search the full directory: dining, stays, aviation, yachts, vehicles, experiences, " \
                     "mobility and business services."
    trail = breadcrumbs(("Home", "/"), ("Discover", ""))
    return render(request, "listing.html", active="explore", title=title, description=page_intro,
                  page_title=page_title, page_intro=page_intro, layout=CATEGORIES.get(category, {}).get("layout", "generic"),
                  hero_image=resolver.hero(category) if category else HERO_IMAGE,
                  breadcrumbs=trail, structured_data=[breadcrumb_schema(trail)], **context)


@app.get("/collections/{category}", response_class=HTMLResponse)
def collections(request: Request, category: str):
    if category not in CATEGORY_LABELS:
        alias = REDIRECTS.get(f"/collections/{category}")
        if alias:
            return RedirectResponse(alias, status_code=302)
        raise HTTPException(404)
    meta = CATEGORIES[category]
    context = _listing_context(request, category)
    trail = breadcrumbs(("Home", "/"), ("Discover", "/explore"), (meta["name"], ""))
    return render(request, "listing.html", active="explore",
                  title=f"{meta['name']} | {SITE_NAME}", description=meta["intro"],
                  page_title=meta["name"], page_intro=meta["intro"], layout=meta["layout"],
                  hero_image=resolver.hero(category), breadcrumbs=trail,
                  structured_data=[breadcrumb_schema(trail)], **context)


@app.get("/search", response_class=HTMLResponse)
def search_page(request: Request):
    query = request.query_params.get("q", "").strip()[:120]
    results = query_items(search=query)[:48] if query else []
    trail = breadcrumbs(("Home", "/"), ("Search", ""))
    return render(request, "search.html", active="explore", query=query, items=results,
                  title=f"Search results | {SITE_NAME}",
                  description="Search every service, destination and experience in the Privilege Office "
                              "directory.",
                  breadcrumbs=trail, structured_data=[breadcrumb_schema(trail)],
                  canonical=f"{base_url()}/search")


@app.get("/experience/{item_id}", response_class=HTMLResponse)
def experience(request: Request, item_id: str):
    item = BY_ID.get(item_id)
    if not item:
        raise HTTPException(404)
    gallery = resolver.gallery(item)
    same_category = [candidate for candidate in CATEGORY_ITEMS.get(item.category, []) if candidate.id != item.id]
    related = [candidate for candidate in same_category if candidate.country == item.country][:3]
    if len(related) < 3:
        related += [candidate for candidate in same_category if candidate not in related][:3 - len(related)]
    trail = breadcrumbs(("Home", "/"), (CATEGORY_LABELS.get(item.category, "Collection"),
                                        f"/collections/{item.category}"), (item.name, ""))
    # Reference entries are not our services and carry no confirmed offer, so no Service/Offer markup is
    # emitted for them: only the breadcrumb, which the page facts fully support.
    indexable = item_indexable(item)
    category_label = CATEGORY_LABELS.get(item.category, "Collection")
    return render(request, "detail.html", active="explore", item=item, gallery=gallery,
                  related=related, menu_image=resolver.menu(item),
                  title=_item_title(item, category_label), description=item.description[:300],
                  og_image=gallery[0] if gallery else "/static/img/privilege-logo-original.png",
                  robots="index, follow, max-image-preview:large" if indexable else "noindex, follow",
                  breadcrumbs=trail, structured_data=[breadcrumb_schema(trail)])


_NAME_USE = Counter(item.name for item in ALL)


def _item_title(item, category_label: str) -> str:
    long_form = f"{item.name} · {category_label} | {SITE_NAME}"
    if len(long_form) <= 65 or _NAME_USE[item.name] > 1:
        return long_form
    return f"{item.name} | {SITE_NAME}"


_DESCRIPTION_USE = Counter(item.description.strip() for item in ALL)


def item_indexable(item) -> bool:
    """Index a catalogue entry only when it has its own description and sits in one of our markets.

    Entries sharing templated copy are useful to browse but are thin as landing pages.
    """
    return _DESCRIPTION_USE[item.description.strip()] == 1 and REGISTRY.locate(item) is not None


# Preserved redirect map from the original routing, plus friendly aliases.
REDIRECTS = {
    "/car-rentals": "/collections/cars",
    "/hotels": "/collections/hotels",
    "/yachts": "/collections/yachts",
    "/jet-skis": "/collections/water",
    "/restaurants": "/collections/restaurants",
    "/lounges": "/collections/nightclubs",
    "/visa-services": "/visas",
    "/collections/nightlife": "/collections/nightclubs",
    "/collections/beach-clubs": "/collections/beach_clubs",
    "/collections/dinner-and-shows": "/collections/dining_entertainment",
    "/collections/private-jets": "/collections/jets",
    "/collections/private-aviation": "/collections/jets",
    "/collections/water-sports": "/collections/water",
    "/collections/sky-experiences": "/collections/air",
    "/collections/desert-adventures": "/collections/desert",
    "/collections/properties": "/collections/villas",
    "/contact-us": "/contact",
    "/dining": "/nightlife",
    "/villas": "/collections/villas",
    "/cars": "/collections/cars",
    "/chauffeurs": "/collections/chauffeurs",
    "/transfers": "/collections/chauffeurs",
    "/jets": "/private-jets",
    "/nightclubs": "/collections/nightclubs",
    "/beach-clubs": "/collections/beach_clubs",
    "/events": "/collections/events",
    "/wellness": "/collections/wellness",
    "/faqs": "/faq",
    "/process": "/how-it-works",
    "/suppliers": "/partners",
    "/partnerships": "/partners",
    "/status": "/request-status",
    "/track": "/request-status",
    "/privacy-policy": "/privacy",
    "/terms-of-service": "/terms",
    "/cookie-policy": "/cookies",
    "/refunds": "/cancellation-policy",
    "/cancellations": "/cancellation-policy",
    "/office/login": "/office",
}


@app.get("/flights", response_class=HTMLResponse)
def flights(request: Request):
    trail = breadcrumbs(("Home", "/"), ("Travel", "/travel"), ("Flights", ""))
    return render(request, "aviation.html", active="travel", mode="flights",
                  title=f"Flight planning | {SITE_NAME}",
                  description="Flight planning across cabin classes. Route requests reviewed by our travel "
                              "desk; fares only from authorised sources.",
                  breadcrumbs=trail, hero_image=resolver.hero("flights"),
                  airports=reference_data.airport_options(80), structured_data=[breadcrumb_schema(trail)])


@app.get("/private-jets", response_class=HTMLResponse)
def private_jets(request: Request):
    trail = breadcrumbs(("Home", "/"), ("Travel", "/travel"), ("Private aviation", ""))
    return render(request, "aviation.html", active="travel", mode="jets",
                  title=f"Private aviation | {SITE_NAME}",
                  description="Aircraft categories from light jets to VIP airliners, with charter enquiries "
                              "coordinated through licensed operators.",
                  breadcrumbs=trail, hero_image=resolver.hero("jets"),
                  aircraft=query_items(category="jets"), structured_data=[breadcrumb_schema(trail)])


@app.get("/visas", response_class=HTMLResponse)
def visas(request: Request):
    trail = breadcrumbs(("Home", "/"), ("Visas & Passports", ""))
    return render(request, "visas.html", active="visas",
                  title=f"Visas & Global Mobility | {SITE_NAME}",
                  description="Guided visa enquiry, document checklists and passport photo preparation, with "
                              "human review and clear statements about what we can and cannot do.",
                  breadcrumbs=trail, guidance=content.VISA_GUIDANCE,
                  structured_data=[breadcrumb_schema(trail)])


@app.get("/passport-atlas", response_class=HTMLResponse)
def passports(request: Request):
    trail = breadcrumbs(("Home", "/"), ("Visas & Passports", "/visas"), ("Passport Atlas", ""))
    return render(request, "passport.html", active="visas",
                  title=f"Passport Atlas | {SITE_NAME}",
                  description="Explore the factors that shape international travel access. A planning "
                              "interface, not a live government rules database.",
                  breadcrumbs=trail, guidance=content.VISA_GUIDANCE,
                  structured_data=[breadcrumb_schema(trail)])


@app.get("/concierge", response_class=HTMLResponse)
def concierge_page(request: Request):
    trail = breadcrumbs(("Home", "/"), ("Private Concierge", ""))
    return render(request, "concierge.html", active="concierge",
                  title=f"Private Concierge | {SITE_NAME}",
                  description="Describe what you need in your own words. Our desk turns it into a structured "
                              "request you review before it is submitted.",
                  breadcrumbs=trail, faq=content.FAQ, trust=content.TRUST,
                  structured_data=[breadcrumb_schema(trail)])


@app.get("/membership", response_class=HTMLResponse)
def membership(request: Request):
    trail = breadcrumbs(("Home", "/"), ("Membership", ""))
    return render(request, "membership.html", active="membership", membership=content.MEMBERSHIP,
                  title=f"Membership | {SITE_NAME}",
                  description="A private relationship for clients who value continuity and discretion. Terms "
                              "are being finalised; registration of interest is open.",
                  breadcrumbs=trail, structured_data=[breadcrumb_schema(trail)])


@app.get("/about", response_class=HTMLResponse)
def about(request: Request):
    trail = breadcrumbs(("Home", "/"), ("Our philosophy", ""))
    return render(request, "about.html", active="about", trust=content.TRUST,
                  title=f"Our philosophy | {SITE_NAME}",
                  description="One accountable office between your plans and their execution. How we work, "
                              "what we verify and where responsibility sits.",
                  breadcrumbs=trail, structured_data=[breadcrumb_schema(trail)])


@app.get("/journal", response_class=HTMLResponse)
def journal(request: Request):
    trail = breadcrumbs(("Home", "/"), ("The Journal", ""))
    return render(request, "journal.html", active="journal", entries=content.JOURNAL,
                  title=f"The Journal | {SITE_NAME}",
                  description="Notes from our world: how private arrangements actually work, from charter "
                              "terms to mobility documents.",
                  breadcrumbs=trail, structured_data=[breadcrumb_schema(trail)])


@app.get("/journal/{slug}", response_class=HTMLResponse)
def journal_entry(request: Request, slug: str):
    entry = content.JOURNAL_BY_SLUG.get(slug)
    if not entry:
        raise HTTPException(404)
    trail = breadcrumbs(("Home", "/"), ("The Journal", "/journal"), (entry["title"], ""))
    schema = {
        "@context": "https://schema.org",
        "@type": "Article",
        "headline": entry["title"],
        "description": entry["summary"],
        "articleSection": entry["kicker"],
        "publisher": {"@type": "Organization", "name": SITE_NAME, "url": base_url()},
    }
    return render(request, "journal_entry.html", active="journal", entry=entry,
                  title=f"{entry['title']} | {SITE_NAME}", description=entry["summary"],
                  og_type="article", breadcrumbs=trail, structured_data=[schema, breadcrumb_schema(trail)])


@app.get("/request", response_class=HTMLResponse)
def request_page(request: Request):
    category = request.query_params.get("category", "").strip()
    item_id = request.query_params.get("item", "").strip()
    destination = request.query_params.get("destination", "Dubai").strip()
    message = request.query_params.get("message", "").strip()[:2000]
    trail = breadcrumbs(("Home", "/"), ("Make a request", ""))
    return render(request, "request.html", active="concierge", category=category,
                  item=BY_ID.get(item_id), destination=destination, preset_message=message,
                  title=f"Make a private request | {SITE_NAME}",
                  description="Describe your requirement and our office will respond with options, "
                              "availability and terms. No reservation is made by submitting this form.",
                  breadcrumbs=trail, structured_data=[breadcrumb_schema(trail)])


@app.get("/privacy", response_class=HTMLResponse)
def privacy(request: Request):
    trail = breadcrumbs(("Home", "/"), ("Privacy notice", ""))
    return render(request, "legal.html", active="legal", document=content.LEGAL["privacy"],
                  title=f"Privacy notice | {SITE_NAME}", breadcrumbs=trail,
                  description="How enquiry information is collected, used and retained.")


@app.get("/terms", response_class=HTMLResponse)
def terms(request: Request):
    trail = breadcrumbs(("Home", "/"), ("Terms of service", ""))
    return render(request, "legal.html", active="legal", document=content.LEGAL["terms"],
                  title=f"Terms of service | {SITE_NAME}", breadcrumbs=trail,
                  description="Terms governing use of this enquiry platform.")


@app.get("/cookies", response_class=HTMLResponse)
def cookies(request: Request):
    trail = breadcrumbs(("Home", "/"), ("Cookie notice", ""))
    return render(request, "legal.html", active="legal", document=content.LEGAL["cookies"],
                  title=f"Cookie notice | {SITE_NAME}", breadcrumbs=trail,
                  description="The cookies and similar technologies this website uses, and why.")


@app.get("/image-credits", response_class=HTMLResponse)
def image_credits(request: Request):
    # CC BY / BY-SA photography must be credited: one line per file in public/images/source/MEDIA_SOURCES.json.
    try:
        sources = json.loads((MEDIA_ROOT / "source" / "MEDIA_SOURCES.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        sources = {}
    body = ["Photographs below are used under the licence shown. Brand plates, flags and illustrative previews "
            "are our own artwork; national flags are in the public domain."]
    body += [f"{s.get('title', '').removeprefix('File:')} — {s.get('author') or 'Unknown author'} — "
             f"{s.get('license', '')} — {s.get('source_page', '')}" for _, s in sorted(sources.items())]
    document = {"title": "Image credits", "status": "Photography sources", "body": body}
    return render(request, "legal.html", active="legal", document=document, title=f"Image credits | {SITE_NAME}",
                  breadcrumbs=breadcrumbs(("Home", "/"), ("Image credits", "")),
                  description="Sources, authors and licences for the photography used on this website.")


@app.get("/accessibility", response_class=HTMLResponse)
def accessibility(request: Request):
    trail = breadcrumbs(("Home", "/"), ("Accessibility", ""))
    return render(request, "legal.html", active="legal", document=content.LEGAL["accessibility"],
                  title=f"Accessibility statement | {SITE_NAME}", breadcrumbs=trail,
                  description="How this website is built and checked for accessibility, and how to report a "
                              "problem.")


@app.get("/cancellation-policy", response_class=HTMLResponse)
def cancellation_policy(request: Request):
    trail = breadcrumbs(("Home", "/"), ("Cancellation and refunds", ""))
    return render(request, "legal.html", active="legal", document=content.LEGAL["cancellation"],
                  title=f"Cancellation and refunds | {SITE_NAME}", breadcrumbs=trail,
                  description="How changes, cancellations and refunds work before and after confirmation.")


# ---------------------------------------------------------------------------
# Contact, process, FAQ, partners, services and request status
# ---------------------------------------------------------------------------
def contact_details() -> dict:
    """Optional direct lines, shown only when the operator configures them."""
    phone = os.environ.get("TPO_CONTACT_PHONE", "").strip()
    whatsapp = os.environ.get("TPO_CONTACT_WHATSAPP", "").strip()
    digits = "".join(ch for ch in whatsapp if ch.isdigit())
    return {
        "email": CONTACT_EMAIL,
        "phone": phone,
        "phone_href": "tel:" + "".join(ch for ch in phone if ch.isdigit() or ch == "+") if phone else "",
        "whatsapp": whatsapp,
        "whatsapp_href": f"https://wa.me/{digits}" if digits else "",
        "address": os.environ.get("TPO_CONTACT_ADDRESS", "").strip(),
    }


@app.get("/contact", response_class=HTMLResponse)
def contact(request: Request):
    trail = breadcrumbs(("Home", "/"), ("Contact", ""))
    schema = {
        "@context": "https://schema.org", "@type": "ContactPage", "name": f"Contact {SITE_NAME}",
        "url": f"{base_url()}/contact", "about": organisation_schema(),
    }
    return render(request, "contact.html", active="contact", contact=content.CONTACT, details=contact_details(),
                  title=f"Contact the office | {SITE_NAME}",
                  description="How to reach The Privilege Office: private requests, the concierge desk, visa and "
                              "mobility support, and supplier partnerships.",
                  breadcrumbs=trail, structured_data=[schema, breadcrumb_schema(trail)])


@app.get("/how-it-works", response_class=HTMLResponse)
def how_it_works(request: Request):
    trail = breadcrumbs(("Home", "/"), ("How it works", ""))
    schema = {
        "@context": "https://schema.org", "@type": "HowTo", "name": "How a request works at The Privilege Office",
        "step": [{"@type": "HowToStep", "position": index + 1, "name": step["title"], "text": step["copy"]}
                 for index, step in enumerate(content.PROCESS)],
    }
    return render(request, "how_it_works.html", active="about", process=content.PROCESS, trust=content.TRUST,
                  title=f"How it works | {SITE_NAME}",
                  description="From request to review, quotation, confirmation and delivery: what happens at each "
                              "stage and who is responsible for what.",
                  breadcrumbs=trail, structured_data=[schema, breadcrumb_schema(trail)])


@app.get("/faq", response_class=HTMLResponse)
def faq_page(request: Request):
    trail = breadcrumbs(("Home", "/"), ("Questions", ""))
    schema = {
        "@context": "https://schema.org", "@type": "FAQPage",
        "mainEntity": [{"@type": "Question", "name": question,
                        "acceptedAnswer": {"@type": "Answer", "text": answer}}
                       for group in content.FAQ_GROUPS for question, answer in group["items"]],
    }
    return render(request, "faq.html", active="about", faq_groups=content.FAQ_GROUPS,
                  title=f"Frequently asked questions | {SITE_NAME}",
                  description="Answers on requests, bookings, prices, payment, visas, documents and privacy.",
                  breadcrumbs=trail, structured_data=[schema, breadcrumb_schema(trail)])


@app.get("/partners", response_class=HTMLResponse)
def partners(request: Request):
    trail = breadcrumbs(("Home", "/"), ("Partners", ""))
    return render(request, "partners.html", active="partners", partners=content.PARTNERS,
                  title=f"Supplier partnerships | {SITE_NAME}",
                  description="Hotels, venues, operators and advisers who would like to work with The Privilege "
                              "Office: what we look for and how verification works.",
                  breadcrumbs=trail, structured_data=[breadcrumb_schema(trail)])


@app.get("/services", response_class=HTMLResponse)
def services(request: Request):
    trail = breadcrumbs(("Home", "/"), ("All services", ""))
    sections = [{"key": key, **meta, "groups": world_groups(key)} for key, meta in WORLDS.items()]
    return render(request, "services.html", active="services", sections=sections,
                  title=f"All services | {SITE_NAME}",
                  description="Every collection the office arranges: travel, stays, aviation, yachts, dining, "
                              "nightlife, experiences, mobility and business services.",
                  breadcrumbs=trail, structured_data=[breadcrumb_schema(trail)])


def _status_page(request: Request, *, result: dict | None = None, error: str = "", reference: str = "",
                 status_code: int = 200):
    trail = breadcrumbs(("Home", "/"), ("Request status", ""))
    response = render(request, "request_status.html", active="concierge", result=result, error=error,
                      reference=reference, process=content.PROCESS, category_labels_extra={
                          "concierge": "Private concierge", "visas": "Visa or mobility support",
                          "membership": "Membership enquiry", "partnership": "Partnership enquiry"},
                      title=f"Request status | {SITE_NAME}",
                      description="Check the stage of a request using its reference number and your email.",
                      breadcrumbs=trail, structured_data=[breadcrumb_schema(trail)])
    response.headers["Cache-Control"] = "no-store"
    response.status_code = status_code
    return response


@app.get("/request-status", response_class=HTMLResponse)
def request_status(request: Request):
    return _status_page(request, reference=request.query_params.get("ref", "").strip()[:20])


@app.post("/request-status", response_class=HTMLResponse)
async def request_status_lookup(request: Request):
    if not security.origin_allowed(request):
        return _status_page(request, error="This form must be submitted from our website.", status_code=403)
    form = parse_qs((await request.body()).decode("utf-8", "replace"))
    reference = (form.get("reference", [""])[0] or "").strip().upper()[:20]
    email = (form.get("email", [""])[0] or "").strip()[:200]
    if not reference or not email:
        return _status_page(request, reference=reference, status_code=422,
                            error="Enter both your reference number and the email address you used.")
    ip = security.client_ip(request)
    if not security.rate_limit(f"status-{ip}", limit=security.env_limit("TPO_LIMIT_STATUS", 20),
                               window=security.env_limit("TPO_LIMIT_WINDOW_SECONDS", 900)):
        return _status_page(request, reference=reference, status_code=429,
                            error="Too many lookups. Please wait a few minutes or contact the office directly.")
    result = store.public_status(reference, email)
    if not result:
        # Same message whether the reference or the email is wrong, so neither can be probed.
        return _status_page(request, reference=reference, status_code=404,
                            error="We could not match that reference and email. Check both and try again.")
    return _status_page(request, result=result, reference=reference)


# ---------------------------------------------------------------------------
# Private office
# ---------------------------------------------------------------------------
@app.get("/office", response_class=HTMLResponse)
def office(request: Request):
    """Staff desk. Rendered only for an authenticated session; credentials never reach the browser."""
    if not security.admin_configured():
        return render(request, "office.html", active="office", admin_disabled=True, logged_in=False,
                      title=f"Office | {SITE_NAME}", canonical=f"{base_url()}/office")
    if not security.request_authenticated(request):
        return render(request, "office.html", active="office", admin_disabled=False, logged_in=False,
                      title=f"Office sign in | {SITE_NAME}", canonical=f"{base_url()}/office")

    params = request.query_params
    reference = params.get("ref", "").strip()
    filters = {
        "status": params.get("status", "").strip(),
        "category": params.get("category", "").strip(),
        "destination": params.get("destination", "").strip(),
        "search": params.get("q", "").strip()[:120],
    }
    enquiries = store.list_enquiries(**filters)
    detail = None
    if reference:
        detail = store.get_enquiry(reference)
        if detail:
            detail["notes"] = store.notes_for(reference)
            detail["timeline"] = store.activity_for(reference)
    return render(request, "office.html", active="office", admin_disabled=False, logged_in=True,
                  enquiries=enquiries, detail=detail, filters=filters, stats=store.stats(),
                  statuses=store.STATUSES, status_labels=store.STATUS_LABELS, priorities=store.PRIORITIES,
                  csrf_token=security.issue_csrf(request.cookies.get(security.SESSION_COOKIE, "")),
                  title=f"Office desk | {SITE_NAME}", canonical=f"{base_url()}/office")


class Login(BaseModel):
    password: str = Field(min_length=1, max_length=200)


@app.post("/office/login")
async def office_login_form(request: Request):
    """No-JavaScript login path: reads the posted form body directly, sets the session, redirects.

    Parsed by hand so the application keeps working without extra form-parsing dependencies.
    """
    if not security.admin_configured():
        return RedirectResponse("/office?state=unconfigured", status_code=303)
    if not security.origin_allowed(request):
        raise HTTPException(403, "Invalid request origin.")
    if not security.rate_limit(f"office-login-{security.client_ip(request)}",
                               limit=security.env_limit("TPO_LIMIT_OFFICE_LOGIN", 5),
                               window=security.env_limit("TPO_LIMIT_WINDOW_SECONDS", 900)):
        return RedirectResponse("/office?state=throttled", status_code=303)
    body = (await request.body()).decode("utf-8", "replace")
    password = (parse_qs(body).get("password", [""])[0] or "")[:200]
    if not security.check_password(password):
        return RedirectResponse("/office?state=denied", status_code=303)
    token = security.issue_session()
    response = RedirectResponse("/office", status_code=303)
    response.set_cookie(value=token, **security.session_cookie_settings())
    response.set_cookie(value=security.issue_csrf(token), **security.csrf_cookie_settings())
    return response


@app.post("/api/office/login")
def office_login(request: Request, payload: Login):
    if not security.admin_configured():
        raise HTTPException(503, "Office access is not configured.")
    if not security.origin_allowed(request):
        raise HTTPException(403, "Invalid request origin.")
    if not security.rate_limit(f"office-login-{security.client_ip(request)}",
                               limit=security.env_limit("TPO_LIMIT_OFFICE_LOGIN", 5),
                               window=security.env_limit("TPO_LIMIT_WINDOW_SECONDS", 900)):
        raise HTTPException(429, "Too many attempts. Try again later.")
    if not security.check_password(payload.password):
        raise HTTPException(401, "Invalid access key.")
    token = security.issue_session()
    response = JSONResponse({"ok": True, "csrf": security.issue_csrf(token)})
    response.set_cookie(value=token, **security.session_cookie_settings())
    response.set_cookie(value=security.issue_csrf(token), **security.csrf_cookie_settings())
    return response


@app.post("/api/office/logout")
def office_logout():
    response = JSONResponse({"ok": True})
    response.delete_cookie(security.SESSION_COOKIE)
    response.delete_cookie(security.CSRF_COOKIE)
    return response


def require_office(request: Request) -> None:
    """Read-only staff guard: a valid session plus an acceptable origin."""
    if not security.request_authenticated(request):
        raise HTTPException(401, "Unauthorized")
    if not security.origin_allowed(request):
        raise HTTPException(403, "Invalid request origin.")


def require_office_mutation(request: Request, submitted_csrf: str = "") -> None:
    """Staff guard for state changes: session, origin and a CSRF token supplied with the request."""
    require_office(request)
    token = submitted_csrf or request.headers.get("x-csrf-token", "")
    if not security.csrf_valid(request, token):
        raise HTTPException(403, "Invalid or missing CSRF token.")


# ---------------------------------------------------------------------------
# Office: destination management and waitlist
# ---------------------------------------------------------------------------
NODE_TYPES_CREATABLE = ("country", "region", "city", "zone", "area")
SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


def refresh_registry() -> None:
    """Re-apply office configuration on top of the reviewed JSON registry."""
    REGISTRY.reload(store.destination_settings(), store.custom_destinations())


def _office_page(request: Request, view: str, **context):
    if not security.admin_configured() or not security.request_authenticated(request):
        return RedirectResponse("/office", status_code=303)
    return render(request, view, active="office", logged_in=True,
                  csrf_token=security.issue_csrf(request.cookies.get(security.SESSION_COOKIE, "")),
                  canonical=f"{base_url()}/office", **context)


@app.get("/office/destinations", response_class=HTMLResponse)
def office_destinations(request: Request):
    params = request.query_params
    selected = REGISTRY.nodes.get(params.get("id", ""))
    status_filter = params.get("status", "")
    counts = store.waitlist_counts()
    rows = []
    for node in REGISTRY.nodes.values():
        if node.type not in ("country", "region", "city", "zone"):
            continue
        status = REGISTRY.status(node)
        if status_filter and status != status_filter:
            continue
        rows.append({"node": node, "status": status, "url": REGISTRY.url(node), "indexable": REGISTRY.indexable(node),
                     "items": len(REGISTRY.items_for(node)), "waitlist": counts.get(node.id, 0),
                     "depth": len(REGISTRY.ancestors(node)), "override": node.id in REGISTRY.settings,
                     "custom": any(row["id"] == node.id for row in REGISTRY.custom)})
    totals = Counter(REGISTRY.status(n) for n in REGISTRY.nodes.values() if n.type in ("country", "region", "city", "zone"))
    seo = {"indexable": sum(1 for r in rows if r["indexable"]),
           "noindex_live": sum(1 for r in rows if r["status"] == "live" and not r["indexable"]),
           "missing_meta": sum(1 for r in rows if r["indexable"] and not r["node"].get("seo_description")),
           "drafts": sum(1 for r in rows if r["node"].get("content_status") == "draft")}
    trail = breadcrumbs(("Office", "/office"), ("Destinations", ""))
    return _office_page(request, "office_destinations.html", rows=rows, selected=selected, totals=totals, seo=seo,
                        status_filter=status_filter, statuses=REGISTRY_STATUSES, settings=REGISTRY.settings,
                        content_statuses=CONTENT_STATUSES, node_types=NODE_TYPES_CREATABLE,
                        notice=params.get("notice", ""), audit=store.admin_audit(20), registry=REGISTRY,
                        title=f"Destinations | Office | {SITE_NAME}", breadcrumbs=trail)


async def _form(request: Request) -> dict:
    form = parse_qs((await request.body()).decode("utf-8", "replace"))
    return {key: values[0] for key, values in form.items()}


@app.post("/office/destinations/{node_id}")
async def office_save_destination(request: Request, node_id: str):
    data = await _form(request)
    require_office_mutation(request, data.get("csrf", ""))
    node = REGISTRY.nodes.get(node_id)
    if not node:
        raise HTTPException(404)
    if data.get("status") and data["status"] not in REGISTRY_STATUSES:
        raise HTTPException(422, "Unknown status.")
    if data.get("content_status") and data["content_status"] not in CONTENT_STATUSES:
        raise HTTPException(422, "Unknown content status.")
    image = (data.get("image") or "").strip()
    if image and not re.fullmatch(r"/(static|media)/[A-Za-z0-9_./-]+\.(jpg|jpeg|png|webp|avif)", image):
        raise HTTPException(422, "Images must be a local /static or /media path.")
    values = {"status": data.get("status", ""), "seo_title": data.get("seo_title", "")[:70],
              "seo_description": data.get("seo_description", "")[:170], "intro": data.get("intro", "")[:1200],
              "content_status": data.get("content_status", ""), "image": image}
    previous = dict(REGISTRY.settings)
    store.save_destination_settings(node_id, values)
    try:
        refresh_registry()
    except RegistryError as exc:
        store.save_destination_settings(node_id, previous.get(node_id, {}))
        refresh_registry()
        raise HTTPException(422, str(exc)) from exc
    return RedirectResponse(f"/office/destinations?id={node_id}&notice=saved", status_code=303)


@app.post("/office/destinations")
async def office_add_destination(request: Request):
    data = await _form(request)
    require_office_mutation(request, data.get("csrf", ""))
    node_type = data.get("type", "")
    parent = (data.get("parent") or "").strip() or None
    slug = (data.get("slug") or "").strip().lower()
    name = (data.get("name") or "").strip()[:120]
    status = data.get("status") or "planned"
    if node_type not in NODE_TYPES_CREATABLE or not SLUG_RE.match(slug) or not name or status not in REGISTRY_STATUSES:
        raise HTTPException(422, "Type, name, a lower-case slug and a valid status are required.")
    if node_type == "country" and parent:
        raise HTTPException(422, "Countries have no parent.")
    if node_type != "country" and parent not in REGISTRY.nodes:
        raise HTTPException(422, "Choose an existing parent destination.")
    node_id = slug if node_type == "country" else f"{parent}-{slug}"
    row = {"id": node_id, "type": node_type, "parent": parent, "slug": slug, "name": name, "status": status,
           "continent": (data.get("continent") or "")[:40], "summary": (data.get("summary") or "")[:400]}
    if node_id in REGISTRY.nodes:
        raise HTTPException(409, "That destination already exists.")
    store.add_custom_destination(row)
    try:
        refresh_registry()
    except RegistryError as exc:
        store.remove_custom_destination(node_id)
        refresh_registry()
        raise HTTPException(422, str(exc)) from exc
    return RedirectResponse(f"/office/destinations?id={node_id}&notice=created", status_code=303)


@app.get("/office/waitlist", response_class=HTMLResponse)
def office_waitlist(request: Request):
    destination = request.query_params.get("destination", "")
    entries = store.waitlist(destination) if destination in REGISTRY.nodes or not destination else []
    counts = store.waitlist_counts()
    summary = sorted(((REGISTRY.nodes[k].name if k in REGISTRY.nodes else k, k, v) for k, v in counts.items()),
                     key=lambda row: -row[2])
    trail = breadcrumbs(("Office", "/office"), ("Waitlist", ""))
    return _office_page(request, "office_waitlist.html", entries=entries, summary=summary, destination=destination,
                        registry=REGISTRY, title=f"Waitlist | Office | {SITE_NAME}", breadcrumbs=trail)


@app.get("/api/office/waitlist.csv")
def office_waitlist_csv(request: Request):
    require_office(request)
    return Response(store.waitlist_csv(), media_type="text/csv",
                    headers={"Content-Disposition": "attachment; filename=privilege-waitlist.csv",
                             "Cache-Control": "no-store"})


class StatusUpdate(BaseModel):
    status: str = ""
    priority: str = ""
    assigned_to: str = Field(default="", max_length=120)
    supplier: str = Field(default="", max_length=160)
    budget: str = Field(default="", max_length=60)
    csrf: str = ""


@app.patch("/api/office/enquiries/{ref}")
def update_enquiry(request: Request, ref: str, payload: StatusUpdate):
    require_office_mutation(request, payload.csrf)
    if payload.status and payload.status not in store.STATUSES:
        raise HTTPException(422, "Unknown status")
    if payload.priority and payload.priority not in store.PRIORITIES:
        raise HTTPException(422, "Unknown priority")
    if not store.update_fields(ref, payload.model_dump(exclude={"csrf"})):
        if not store.get_enquiry(ref):
            raise HTTPException(404, "Unknown reference")
    return {"ok": True, "enquiry": store.get_enquiry(ref)}


class Note(BaseModel):
    body: str = Field(min_length=1, max_length=4000)
    csrf: str = ""


@app.post("/api/office/enquiries/{ref}/notes")
def add_office_note(request: Request, ref: str, payload: Note):
    require_office_mutation(request, payload.csrf)
    if not store.get_enquiry(ref):
        raise HTTPException(404, "Unknown reference")
    note_id = store.add_note(ref, payload.body.strip())
    return {"ok": True, "id": note_id, "notes": store.notes_for(ref)}


@app.get("/api/office/stats")
def office_stats(request: Request):
    require_office(request)
    return store.stats()


@app.get("/api/office/export.csv")
def office_export(request: Request):
    require_office(request)
    body = store.export_csv()
    return Response(body, media_type="text/csv",
                    headers={"Content-Disposition": 'attachment; filename="tpo-enquiries.csv"',
                             "Cache-Control": "no-store"})


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------
@app.get("/api/catalog")
def api_catalog(category: str = "", country: str = "", destination: str = "", q: str = "",
                sort: str = "curated", limit: int = Query(50, ge=1, le=250)):
    results = query_items(category=category, destination=destination or country, search=q, sort=sort)
    return {"count": len(results), "total_catalogue": len(ALL),
            "items": [item.dict() for item in results[:limit]]}


@app.get("/api/search")
def api_search(q: str = "", limit: int = Query(12, ge=1, le=50)):
    return {"query": q, "results": [
        {"id": item.id, "name": item.name, "category": item.category,
         "label": CATEGORY_LABELS.get(item.category, item.category),
         "location": item.location, "country": item.country, "url": item.url,
         "image": resolver.primary(item), "hint": menu_hint(item)}
        for item in search_items(q, limit)]}


@app.get("/api/facets/{category}")
def api_facets(category: str):
    if category not in CATEGORY_LABELS:
        raise HTTPException(404)
    return {"category": category,
            "facets": [{"field": field, "label": FILTER_FIELDS.get(field, field.title()),
                        "options": facet_options(category, field)}
                       for field in CATEGORIES[category]["filters"]]}


class ConciergeInput(BaseModel):
    text: str = Field(min_length=3, max_length=4000)


@app.post("/api/concierge/parse")
def api_concierge_parse(request: Request, payload: ConciergeInput):
    if not security.origin_allowed(request):
        raise HTTPException(403, "Invalid request origin.")
    if not security.rate_limit(f"parse-{security.client_ip(request)}",
                               limit=security.env_limit("TPO_LIMIT_PARSE", 40),
                               window=security.env_limit("TPO_LIMIT_WINDOW_SECONDS", 900)):
        raise HTTPException(429, "Too many requests.")
    structure = concierge.parse(payload.text)
    return {"ok": True, "structure": structure, "message": concierge.to_message(structure),
            "provider": concierge.provider_status()}


class Enquiry(BaseModel):
    name: str = Field(min_length=2, max_length=140)
    email: EmailStr
    phone: str = Field(default="", max_length=50)
    category: str = Field(default="concierge", max_length=90)
    item: str = Field(default="", max_length=180)
    destination: str = Field(default="Dubai", max_length=90)
    date: str = Field(default="", max_length=50)
    guests: str = Field(default="", max_length=20)
    budget: str = Field(default="", max_length=60)
    message: str = Field(min_length=5, max_length=4000)
    consent: bool = False
    website: str = Field(default="", max_length=200)
    route: str = Field(default="", max_length=200)
    structured: dict | None = None
    # Client-generated retry key: the same key always maps to the same enquiry.
    request_id: str = Field(default="", max_length=64, pattern=r"^[A-Za-z0-9-]*$")

    @field_validator("name", "category", "item", "destination", "date", "guests", "message", "budget")
    @classmethod
    def trim(cls, value: str) -> str:
        return value.strip()


@app.post("/api/enquiries")
def create_enquiry(request: Request, payload: Enquiry):
    if not security.origin_allowed(request):
        return JSONResponse({"error": "Invalid request origin."}, status_code=403)
    if payload.website:
        return JSONResponse({"ok": True, "message": "Request received."}, status_code=202)
    if not payload.consent:
        raise HTTPException(422, "Consent is required.")
    ip = security.client_ip(request)
    if not security.rate_limit(f"enquiry-{ip}",
                               limit=security.env_limit("TPO_LIMIT_ENQUIRY", 12),
                               window=security.env_limit("TPO_LIMIT_WINDOW_SECONDS", 900)):
        raise HTTPException(429, "Too many requests. Please contact our office directly.")
    try:
        reference = store.create_enquiry(payload.model_dump(), structured=payload.structured,
                                         source_route=payload.route or str(request.url.path))
    except sqlite3.Error as exc:
        raise HTTPException(500, "Unable to save your request. Please contact us by email.") from exc
    return {
        "ok": True,
        "reference": reference,
        "status": "received",
        "message": "Your private request has been received for review. No booking or supplier "
                   "availability has been confirmed.",
        "next_steps": [
            "An advisor reviews the request and the requirements behind it.",
            "We approach the relevant suppliers for availability and terms.",
            "You receive a written quotation before anything is committed.",
        ],
    }


@app.get("/api/health")
def health():
    ok, message = store.health()
    payload = {
        "status": "ok" if ok else "degraded",
        "storage": message,
        "booking_mode": "enquiry_only",
        "datasets": reference_data.summary(),
        "catalogue": COUNTS,
        "concierge": concierge.provider_status(),
        "integrations": {"travelpayouts": travelpayouts.client().status()},
    }
    return payload if ok else JSONResponse(payload, status_code=503)


# ---------------------------------------------------------------------------
# Redirects, robots, sitemap, errors
# ---------------------------------------------------------------------------
def _redirect_endpoint(target: str):
    def _handler() -> RedirectResponse:
        return RedirectResponse(target, status_code=302)

    return _handler


for _path, _target in REDIRECTS.items():
    app.add_api_route(_path, _redirect_endpoint(_target), methods=["GET"], include_in_schema=False)


try:
    refresh_registry()
except (sqlite3.Error, RegistryError) as _exc:  # configuration must never stop the public site booting
    print(f"Registry overrides not applied: {_exc}")


@app.get("/robots.txt")
def robots():
    return Response(
        "User-agent: *\nAllow: /\nDisallow: /office\nDisallow: /api/\n"
        f"Sitemap: {base_url()}/sitemap.xml\n",
        media_type="text/plain")


def _sitemap_sets() -> dict[str, list[str]]:
    core = ["/", "/travel", "/stays", "/transport", "/experiences", "/nightlife", "/business", "/destinations",
            "/explore", "/flights", "/private-jets", "/visas", "/passport-atlas", "/concierge",
            "/membership", "/about", "/journal", "/request", "/privacy", "/terms",
            "/contact", "/how-it-works", "/faq", "/partners", "/services",
            "/cookies", "/accessibility", "/cancellation-policy"]
    core += [f"/collections/{slug}" for slug in CATEGORY_LABELS]
    core += [f"/journal/{entry['slug']}" for entry in content.JOURNAL]
    places = [REGISTRY.url(node) for node in REGISTRY.nodes.values()
              if node.type in ("country", *PLACE_PAGE_TYPES) and REGISTRY.url(node) and REGISTRY.indexable(node)
              and not REGISTRY.merged_into_parent(node)]
    return {"core": core, "destinations": sorted(set(places)),
            "experiences": [f"/experience/{item.id}" for item in ALL if item_indexable(item)]}


def _urlset(paths: list[str]) -> Response:
    xml = ('<?xml version="1.0" encoding="UTF-8"?>'
           '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
           + "".join(f"<url><loc>{xml_escape(base_url() + path)}</loc></url>" for path in paths)
           + "</urlset>")
    return Response(xml, media_type="application/xml")


@app.get("/sitemap.xml")
def sitemap():
    """Sitemap index; one child sitemap per content type, each listing indexable URLs only."""
    xml = ('<?xml version="1.0" encoding="UTF-8"?>'
           '<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
           + "".join(f"<sitemap><loc>{xml_escape(base_url())}/sitemaps/{name}.xml</loc></sitemap>"
                     for name in _sitemap_sets())
           + "</sitemapindex>")
    return Response(xml, media_type="application/xml")


@app.get("/sitemaps/{name}.xml")
def sitemap_child(name: str):
    sets = _sitemap_sets()
    if name not in sets:
        raise HTTPException(404)
    return _urlset(sets[name])


@app.exception_handler(404)
async def not_found(request: Request, exc):
    response = render(request, "404.html", title=f"Page not found | {SITE_NAME}",
                      canonical=base_url(), active="", robots="noindex, follow")
    response.status_code = 404
    return response


@app.exception_handler(500)
async def server_error(request: Request, exc):
    response = render(request, "error.html", title=f"Something went wrong | {SITE_NAME}",
                      canonical=base_url(), active="", robots="noindex, follow")
    response.status_code = 500
    return response


if __name__ == "__main__":
    import uvicorn

    # Binding to all interfaces is intended for container/host deployment; see the Dockerfile.
    uvicorn.run("app.main:app", host="0.0.0.0", port=int(os.getenv("PORT", "8000")),  # noqa: S104
                reload=False)
