"""The Privilege Office: private concierge enquiry platform.

Server-rendered FastAPI application. No claim of live booking is made anywhere until a
verified supplier integration exists; the interface keeps enquiry, quotation and
confirmation distinct at every step.
"""
from __future__ import annotations

import os
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlencode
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
from .media import HERO_IMAGE, MEDIA_ROOT, resolver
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
views.env.globals.update(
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
    {"label": "Destinations", "url": "/destinations", "key": "destinations", "mega": "destinations"},
    {"label": "Travel", "url": "/travel", "key": "travel", "mega": "travel"},
    {"label": "Experiences", "url": "/experiences", "key": "experiences", "mega": "experiences"},
    {"label": "Dining & Nightlife", "url": "/nightlife", "key": "dining", "mega": "dining"},
    {"label": "Visas & Passports", "url": "/visas", "key": "visas", "mega": "visas"},
    {"label": "Business Services", "url": "/business", "key": "business", "mega": "business"},
    {"label": "Private Concierge", "url": "/concierge", "key": "concierge", "mega": ""},
]

MEGA_LINKS = {
    "visas": [
        {"label": "Global mobility desk", "url": "/visas"},
        {"label": "Passport atlas", "url": "/passport-atlas"},
        {"label": "Document checklists", "url": "/visas#checklists"},
        {"label": "Photo preparation", "url": "/visas#photo-studio"},
        {"label": "Start a visa enquiry", "url": "/request?category=visas"},
    ],
    "business": [
        {"label": "Business & relocation", "url": "/collections/business"},
        {"label": "Corporate concierge", "url": "/experience/business-corporate-concierge"},
        {"label": "Commercial enquiries", "url": "/request?category=business"},
    ],
    "destinations": [],
    "travel": [
        {"label": "Flight planning", "url": "/flights"},
        {"label": "Private aviation", "url": "/private-jets"},
        {"label": "Yachts & charters", "url": "/collections/yachts"},
        {"label": "Chauffeur & transfers", "url": "/collections/chauffeurs"},
    ],
}

COUNTRIES = [
    {"slug": entry["slug"], "name": entry["name"], "region": entry["region"],
     "caption": entry["caption"], "status": entry["status"], "image": entry["image"]}
    for entry in content.DESTINATIONS
]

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
        {"label": "Make a request", "url": "/request"},
    ]},
]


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
        "countries": COUNTRIES,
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
                       "business services in Dubai, Sri Lanka and beyond.",
        "og_type": "website",
        "structured_data": [],
        "mega_groups": {
            "travel": world_groups("travel"),
            "experiences": world_groups("experiences"),
            "dining": world_groups("dining"),
            "business": world_groups("business"),
        },
        "concierge_status": concierge.provider_status(),
        "counts": COUNTS,
    }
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
        description="A private office for travel, dining, experiences, private aviation, yachts, mobility and "
                    "business services. Requests reviewed by people, in Dubai, Sri Lanka and beyond.",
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
    return render(request, "destinations.html", active="destinations",
                  title=f"Destinations | {SITE_NAME}",
                  description="Dubai, Sri Lanka and Morocco: destination knowledge, local suppliers and "
                              "privately arranged experiences.",
                  breadcrumbs=breadcrumbs(("Home", "/"), ("Destinations", "")))


@app.get("/destinations/{slug}", response_class=HTMLResponse)
def destination(request: Request, slug: str):
    entry = content.DESTINATION_BY_SLUG.get(slug)
    if not entry:
        raise HTTPException(404)
    trail = breadcrumbs(("Home", "/"), ("Destinations", "/destinations"), (entry["name"], ""))
    return render(request, "destination.html", active="destinations", country=entry,
                  items=query_items(destination=entry["name"])[:9],
                  title=f"{entry['name']} | {SITE_NAME}", description=entry["intro"],
                  og_image=entry["image"], breadcrumbs=trail,
                  structured_data=[breadcrumb_schema(trail)])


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
    schema = {
        "@context": "https://schema.org",
        "@type": "Service",
        "name": item.name,
        "description": item.description,
        "category": CATEGORY_LABELS.get(item.category, item.category),
        "areaServed": item.country,
        "provider": {"@type": "Organization", "name": SITE_NAME, "url": base_url()},
        "offers": {"@type": "Offer", "availability": "https://schema.org/PreOrder",
                   "description": "Arranged by request. Availability and pricing are confirmed by the supplier."},
    }
    return render(request, "detail.html", active="explore", item=item, gallery=gallery,
                  related=related, menu_image=resolver.menu(item),
                  title=f"{item.name} | {SITE_NAME}", description=item.description[:300],
                  og_image=gallery[0] if gallery else "/static/img/privilege-logo-original.png",
                  breadcrumbs=trail, structured_data=[schema, breadcrumb_schema(trail)])


# Preserved redirect map from the original routing, plus friendly aliases.
REDIRECTS = {
    "/car-rentals": "/collections/cars",
    "/hotels": "/collections/hotels",
    "/yachts": "/collections/yachts",
    "/jet-skis": "/collections/water",
    "/restaurants": "/collections/restaurants",
    "/lounges": "/collections/nightclubs",
    "/visa-services": "/visas",
    "/contact": "/request",
    "/collections/nightlife": "/collections/nightclubs",
    "/collections/beach-clubs": "/collections/beach_clubs",
    "/collections/dinner-and-shows": "/collections/dining_entertainment",
    "/collections/private-jets": "/collections/jets",
    "/collections/private-aviation": "/collections/jets",
    "/collections/water-sports": "/collections/water",
    "/collections/sky-experiences": "/collections/air",
    "/collections/desert-adventures": "/collections/desert",
    "/collections/properties": "/collections/villas",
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


@app.get("/robots.txt")
def robots():
    return Response(
        "User-agent: *\nAllow: /\nDisallow: /office\nDisallow: /api/\n"
        f"Sitemap: {base_url()}/sitemap.xml\n",
        media_type="text/plain")


@app.get("/sitemap.xml")
def sitemap():
    paths = ["/", "/travel", "/experiences", "/nightlife", "/business", "/destinations",
             "/destinations/dubai", "/destinations/sri-lanka", "/destinations/morocco",
             "/explore", "/flights", "/private-jets", "/visas", "/passport-atlas", "/concierge",
             "/membership", "/about", "/journal", "/request", "/privacy", "/terms"]
    paths += [f"/collections/{slug}" for slug in CATEGORY_LABELS]
    paths += [f"/experience/{item.id}" for item in ALL if item.country == "Dubai"]
    paths += [f"/journal/{entry['slug']}" for entry in content.JOURNAL]
    xml = ('<?xml version="1.0" encoding="UTF-8"?>'
           '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
           + "".join(f"<url><loc>{xml_escape(base_url() + path)}</loc></url>" for path in paths)
           + "</urlset>")
    return Response(xml, media_type="application/xml")


@app.exception_handler(404)
async def not_found(request: Request, exc):
    response = render(request, "404.html", title=f"Page not found | {SITE_NAME}",
                      canonical=base_url(), active="")
    response.status_code = 404
    return response


if __name__ == "__main__":
    import uvicorn

    # Binding to all interfaces is intended for container/host deployment; see the Dockerfile.
    uvicorn.run("app.main:app", host="0.0.0.0", port=int(os.getenv("PORT", "8000")),  # noqa: S104
                reload=False)
