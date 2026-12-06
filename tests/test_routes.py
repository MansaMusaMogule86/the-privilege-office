"""Route, enquiry-flow and access-control tests for the whole application."""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ["TPO_DB_PATH"] = str(Path(tempfile.gettempdir()) / "tpo_route_tests.sqlite3")

from fastapi.testclient import TestClient  # noqa: E402

from app import catalog, security, store  # noqa: E402
from app.main import app  # noqa: E402

client = TestClient(app)

PUBLIC_ROUTES = [
    "/", "/travel", "/experiences", "/nightlife", "/business", "/destinations",
    "/destinations/dubai", "/destinations/sri-lanka", "/destinations/morocco",
    "/explore", "/flights", "/private-jets", "/car-rentals", "/hotels", "/yachts", "/jet-skis",
    "/restaurants", "/lounges", "/visa-services", "/contact",
    "/visas", "/passport-atlas", "/concierge", "/membership", "/about", "/journal",
    "/journal/reading-charter-terms", "/request", "/privacy", "/terms", "/search",
    "/collections/restaurants", "/collections/nightlife", "/collections/beach_clubs",
    "/collections/dining_entertainment", "/collections/hotels", "/collections/villas",
    "/collections/cars", "/collections/chauffeurs", "/collections/flights", "/collections/jets",
    "/collections/yachts", "/collections/water", "/collections/desert", "/collections/air",
    "/collections/wellness", "/collections/culture", "/collections/events", "/collections/business",
    "/experience/restaurants-nobu", "/experience/cars-rolls-royce-ghost", "/experience/yachts-azimut-63",
    "/experience/jets-cessna-citation-m2", "/office", "/robots.txt", "/sitemap.xml",
    "/api/health", "/api/catalog", "/api/search?q=yacht", "/api/facets/cars",
    "/how-it-works", "/faq", "/partners", "/services", "/request-status", "/cookies",
    "/accessibility", "/cancellation-policy", "/contact-us", "/track", "/dining", "/jets",
]


@pytest.mark.parametrize("path", PUBLIC_ROUTES)
def test_public_routes_respond(path):
    response = client.get(path, follow_redirects=True)
    assert response.status_code == 200, f"{path} -> {response.status_code}"


def test_every_catalogue_entry_has_a_page():
    for item in catalog.ALL:
        response = client.get(f"/experience/{item.id}")
        assert response.status_code == 200, f"{item.id} -> {response.status_code}"


def test_filtered_listing_and_search_results():
    listing = client.get("/collections/cars?vehicle_class=Sport")
    assert listing.status_code == 200
    assert "Lamborghini" in listing.text or "Ferrari" in listing.text
    search = client.get("/search?q=jet")
    assert search.status_code == 200
    assert "jet" in search.text.lower()


def test_unknown_paths_return_the_branded_404():
    response = client.get("/experience/not-a-real-entry")
    assert response.status_code == 404
    page = response.text.lower()
    assert "beyond the" in page and "itinerary" in page


def test_listings_never_present_instant_booking():
    page = client.get("/collections/yachts").text.lower()
    assert "confirmed by our team" in page or "arranged by request" in page


def test_enquiry_persists_with_reference_and_honest_status():
    response = client.post("/api/enquiries", json={
        "name": "Route Test", "email": "route@example.com", "phone": "+971500000000",
        "category": "yachts", "item": "Azimut 63", "destination": "Dubai",
        "date": "2026-12-24", "guests": "6", "message": "Please arrange a sunset charter.",
        "consent": True,
    })
    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["reference"].startswith("TPO-")
    assert payload["status"] == "received"
    assert "No booking" in payload["message"]
    assert store.get_enquiry(payload["reference"])["name"] == "Route Test"


def test_retried_enquiry_with_same_request_id_keeps_one_record():
    body = {"name": "Retry Guest", "email": "retry@example.com", "category": "cars", "item": "Range Rover",
            "message": "Pickup at the airport please.", "consent": True,
            "request_id": "2f1c9a4e-7b1d-4c55-9e0a-1d2b3c4d5e6f"}
    first = client.post("/api/enquiries", json=body).json()["reference"]
    second = client.post("/api/enquiries", json=body).json()["reference"]
    assert first == second
    rows = [row for row in store.list_enquiries(search="retry@example.com") if row["request_key"] == body["request_id"]]
    assert len(rows) == 1
    other = client.post("/api/enquiries", json={**body, "request_id": "another-key"}).json()["reference"]
    assert other != first
    bad = client.post("/api/enquiries", json={**body, "request_id": "bad key; drop"})
    assert bad.status_code == 422


def test_consent_and_honeypot_behaviour():
    missing = client.post("/api/enquiries", json={
        "name": "No Consent", "email": "no@example.com", "message": "Enquiry without consent"})
    assert missing.status_code == 422
    trapped = client.post("/api/enquiries", json={
        "name": "Bot", "email": "bot@example.com", "message": "Honeypot hit", "consent": True,
        "website": "http://spam.example"})
    assert trapped.status_code == 202
    assert store.list_enquiries(search="bot@example.com") == []


def test_validation_rejects_invalid_input():
    response = client.post("/api/enquiries", json={
        "name": "A", "email": "not-an-email", "message": "hi", "consent": True})
    assert response.status_code == 422


def test_office_is_disabled_without_configuration():
    os.environ.pop("TPO_ADMIN_KEY", None)
    os.environ.pop("TPO_SESSION_SECRET", None)
    page = client.get("/office")
    assert page.status_code == 200
    assert "Office access not configured" in page.text
    assert client.post("/api/office/login", json={"password": "admin"}).status_code == 503


def test_office_form_login_is_inert_without_configuration():
    """With no key configured, posting the sign-in form must not create a session."""
    security.reset_rate_limits()
    client.cookies.clear()
    response = client.post("/office/login", data={"password": "anything"}, follow_redirects=False)
    assert response.status_code == 303
    assert response.headers["location"] == "/office?state=unconfigured"
    assert "tpo_session" not in response.cookies
    assert "Office access not configured" in client.get("/office").text


def test_staff_login_workflow(monkeypatch):
    monkeypatch.setenv("TPO_ADMIN_KEY", "route-test-only-key-not-deployed")
    monkeypatch.setenv("TPO_SESSION_SECRET", "route-test-only-session-secret-value")
    security.reset_rate_limits()

    assert client.post("/api/office/login", json={"password": "wrong"}).status_code == 401
    login = client.post("/api/office/login", json={"password": "route-test-only-key-not-deployed"})
    assert login.status_code == 200
    csrf = login.json()["csrf"]

    assert "Office desk" in client.get("/office").text

    reference = store.create_enquiry({"name": "Staff Flow", "email": "staff@example.com",
                                      "message": "Please arrange transfers."}, source_route="/test")

    # A state-changing call without the CSRF token must be refused.
    refused = client.patch(f"/api/office/enquiries/{reference}", json={"status": "in_review"})
    assert refused.status_code == 403

    updated = client.patch(f"/api/office/enquiries/{reference}",
                           json={"status": "in_review", "assigned_to": "Advisor B", "csrf": csrf})
    assert updated.status_code == 200, updated.text
    assert store.get_enquiry(reference)["status"] == "in_review"

    rejected = client.patch(f"/api/office/enquiries/{reference}",
                            json={"status": "teleported", "csrf": csrf})
    assert rejected.status_code == 422

    note = client.post(f"/api/office/enquiries/{reference}/notes",
                       json={"body": "Supplier contacted.", "csrf": csrf})
    assert note.status_code == 200 and note.json()["notes"]

    stats = client.get("/api/office/stats")
    assert stats.status_code == 200 and stats.json()["total"] >= 1

    export = client.get("/api/office/export.csv")
    assert export.status_code == 200 and "text/csv" in export.headers["content-type"]

    assert client.post("/api/office/logout").status_code == 200
    assert client.get("/api/office/stats").status_code == 401


def test_concierge_parse_endpoint():
    response = client.post("/api/concierge/parse", json={
        "text": "private villa in Sri Lanka and flights from Dubai for four people in March"})
    assert response.status_code == 200
    payload = response.json()
    assert payload["structure"]["destination"] == "Sri Lanka"
    assert payload["provider"]["llm_active"] is False
    assert payload["message"]


def test_office_form_login_works_without_javascript(monkeypatch):
    """The sign-in form must work as a plain HTML post: no JavaScript, no key in the URL."""
    monkeypatch.setenv("TPO_ADMIN_KEY", "form-login-test-key-not-deployed")
    monkeypatch.setenv("TPO_SESSION_SECRET", "form-login-test-session-secret-value")
    security.reset_rate_limits()
    client.cookies.clear()

    denied = client.post("/office/login", data={"password": "nope"}, follow_redirects=False)
    assert denied.status_code == 303
    assert denied.headers["location"] == "/office?state=denied"

    accepted = client.post("/office/login",
                           data={"password": "form-login-test-key-not-deployed"},
                           follow_redirects=False)
    assert accepted.status_code == 303
    assert accepted.headers["location"] == "/office"
    assert "tpo_session" in accepted.cookies or "tpo_session" in client.cookies
    assert "Office desk" in client.get("/office").text
    client.cookies.clear()


def test_rate_limit_configuration_reads_environment(monkeypatch):
    """Limits are configurable because shared networks put many guests behind one address."""
    monkeypatch.setenv("TPO_LIMIT_ENQUIRY", "25")
    assert security.env_limit("TPO_LIMIT_ENQUIRY", 12) == 25
    monkeypatch.setenv("TPO_LIMIT_ENQUIRY", "0")
    assert security.env_limit("TPO_LIMIT_ENQUIRY", 12) == 12
    monkeypatch.setenv("TPO_LIMIT_ENQUIRY", "not-a-number")
    assert security.env_limit("TPO_LIMIT_ENQUIRY", 12) == 12
    monkeypatch.delenv("TPO_LIMIT_ENQUIRY", raising=False)
    assert security.env_limit("TPO_LIMIT_ENQUIRY", 12) == 12


def test_origin_protection_blocks_foreign_posts():
    response = client.post("/api/enquiries", headers={"Origin": "https://evil.example"}, json={
        "name": "Foreign", "email": "foreign@example.com", "message": "Cross origin attempt",
        "consent": True})
    assert response.status_code == 403


def test_security_headers_are_present():
    headers = client.get("/").headers
    assert headers["X-Content-Type-Options"] == "nosniff"
    assert headers["X-Frame-Options"] == "DENY"
    csp = headers["Content-Security-Policy"]
    assert "default-src 'self'" in csp
    # The passport photo workspace loads a client-side blob URL, so img-src must permit blob:.
    assert "blob:" in csp.split("img-src", 1)[1].split(";", 1)[0]
    assert "frame-ancestors 'none'" in csp


def all_sitemaps() -> str:
    import re
    index = client.get("/sitemap.xml").text
    assert "<sitemapindex" in index
    return "".join(client.get(loc.split("theprivilegeoffice.com", 1)[1]).text
                   for loc in re.findall(r"<loc>([^<]+)</loc>", index))


def test_sitemap_and_robots_are_consistent():
    sitemap = all_sitemaps()
    assert "/experience/restaurants-nobu" in sitemap
    assert "/destinations/sri-lanka" in sitemap
    robots = client.get("/robots.txt").text
    assert "Disallow: /office" in robots and "Sitemap:" in robots


def test_structured_data_and_metadata():
    page = client.get("/experience/restaurants-nobu").text
    assert "application/ld+json" in page
    assert "BreadcrumbList" in page
    assert '<link rel="canonical"' in page
    assert 'property="og:image"' in page


def test_media_and_static_assets_are_served():
    image = client.get("/media/restaurants/Nobu/image1.jpg")
    assert image.status_code == 200
    assert image.headers["content-type"].startswith("image/")
    assert client.get("/static/css/style.css").status_code == 200
    assert client.get("/static/js/app.js").status_code == 200




NEW_PAGES = {
    "/contact": "Every route leads here",
    "/how-it-works": "Confirmation later",
    "/faq": "Clear answers",
    "/partners": "stand behind",
    "/services": "arrange.",
    "/request-status": "stands today",
    "/cookies": "Cookie notice",
    "/accessibility": "Accessibility statement",
    "/cancellation-policy": "Cancellation and refunds",
}


@pytest.mark.parametrize("path,marker", NEW_PAGES.items())
def test_new_pages_render_real_content(path, marker):
    response = client.get(path)
    assert response.status_code == 200
    assert marker in response.text
    assert "built-in method" not in response.text


def test_contact_is_a_page_not_a_redirect():
    response = client.get("/contact", follow_redirects=False)
    assert response.status_code == 200


@pytest.mark.parametrize("path", ["/", "/about", "/membership", "/destinations/dubai", "/concierge"])
def test_no_dict_method_leaks_into_copy(path):
    text = client.get(path).text
    assert "built-in method" not in text
    assert "\u00e2\u20ac" not in text and "\u00c3" not in text  # no mojibake


def test_request_status_lookup_requires_matching_email():
    store.init()
    created = client.post("/api/enquiries", json={
        "name": "Status Tester", "email": "status@example.com", "message": "Checking the status page.",
        "consent": True})
    reference = created.json()["reference"]
    ok = client.post("/request-status", data={"reference": reference.lower(), "email": "STATUS@example.com"})
    assert ok.status_code == 200
    assert "New enquiry" in ok.text
    assert "Checking the status page." not in ok.text  # contents are never shown
    wrong = client.post("/request-status", data={"reference": reference, "email": "other@example.com"})
    assert wrong.status_code == 404
    missing = client.post("/request-status", data={"reference": "", "email": ""})
    assert missing.status_code == 422
    foreign = client.post("/request-status", data={"reference": reference, "email": "status@example.com"},
                          headers={"origin": "https://attacker.example"})
    assert foreign.status_code == 403


def test_sitemap_lists_new_pages():
    xml = all_sitemaps()
    for path in NEW_PAGES:
        if path == "/request-status":
            assert f"{path}</loc>" not in xml  # private utility page, noindex
        else:
            assert f"{path}</loc>" in xml


# --------------------------------------------------------------------------- menus, maps and the zoom viewer
def test_reviewed_wrong_menus_are_never_shown():
    from app.catalog import BY_ID
    from app.media import media_review, resolver

    hidden = media_review()
    assert "source/nightclubs/Ora/menu.jpg" in hidden and "source/nightclubs/Socialista/menu.jpg" in hidden
    for item_id in ("nightclubs-ora", "nightclubs-socialista", "nightclubs-avenue", "restaurants-salvaje"):
        assert resolver.menu(BY_ID[item_id]) == ""
        page = client.get(f"/experience/{item_id}").text
        assert "View menu" not in page and 'id="menu"' not in page


def test_designed_menu_plates_are_not_offered_as_menus():
    from types import SimpleNamespace

    from app.media import resolver

    fake = SimpleNamespace(id="none", category="nightclubs", source_dir="", hotel_file="")
    assert resolver.menu(fake) == ""


def test_venue_pages_offer_google_maps_directions():
    from app.catalog import BY_ID
    from app.main import maps_links

    links = maps_links(BY_ID["restaurants-nobu"])
    assert links["directions"].startswith("https://www.google.com/maps/dir/?api=1&destination=Nobu%20restaurant")
    assert "Atlantis%20The%20Palm" in links["directions"]
    assert maps_links(BY_ID["cars-rolls-royce-ghost"]) is None       # no fixed address for a rental car
    page = client.get("/experience/restaurants-nobu").text
    assert "Take me there" in page and "openstreetmap" not in page


def test_zoom_viewer_is_on_every_page_and_menus_open_it():
    page = client.get("/").text
    assert 'id="zoomer"' in page and "/static/js/zoom.js" in page
    assert client.get("/static/js/zoom.js").status_code == 200


def test_image_credits_list_every_sourced_photo():
    import json

    from app.media import MEDIA_ROOT

    sources = json.loads((MEDIA_ROOT / "source" / "MEDIA_SOURCES.json").read_text(encoding="utf-8"))
    page = client.get("/image-credits").text
    assert sources
    for path, entry in sources.items():
        assert (MEDIA_ROOT / path).exists(), path
        assert entry["license"] and entry["source_page"] in page
