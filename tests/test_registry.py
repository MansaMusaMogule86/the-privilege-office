"""Destination registry, statuses, coming-soon previews, waitlist and office destination management."""
from __future__ import annotations

import os
import re
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("TPO_DB_PATH", str(Path(tempfile.gettempdir()) / "tpo_route_tests.sqlite3"))

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app import security, store  # noqa: E402
from app.main import app, refresh_registry  # noqa: E402
from app.registry import COVERAGE_STATES, LEGACY_MAP, REGISTRY, RegistryError  # noqa: E402
from app.taxonomy import CATEGORIES  # noqa: E402

client = TestClient(app)


def regions(code):
    return [n for n in REGISTRY.nodes[code].children if n.type == "region"]


def sitemap_text() -> str:
    index = client.get("/sitemap.xml").text
    return "".join(client.get(loc.split(".com", 1)[1]).text for loc in re.findall(r"<loc>([^<]+)</loc>", index))


# --------------------------------------------------------------------------- geography
def test_complete_administrative_coverage():
    assert len(regions("ae")) == 7
    assert len(regions("ma")) == 12
    assert len(regions("lk")) == 9
    assert len([n for n in REGISTRY.nodes.values() if n.type == "district"]) == 25
    assert {n.get("iso_3166_2") for n in regions("ae")} == {
        "AE-AZ", "AE-DU", "AE-SH", "AE-AJ", "AE-UQ", "AE-RK", "AE-FU"}
    assert {n.get("iso_3166_2") for n in regions("ma")} == {f"MA-{i:02d}" for i in range(1, 13)}


@pytest.mark.parametrize("country,slug", [
    ("morocco", "marrakech"), ("morocco", "casablanca"), ("morocco", "rabat"), ("morocco", "tangier"),
    ("morocco", "agadir"), ("morocco", "essaouira"), ("morocco", "fes"), ("morocco", "chefchaouen"),
    ("morocco", "merzouga"), ("morocco", "ouarzazate"), ("morocco", "ifrane"), ("morocco", "dakhla"),
    ("sri-lanka", "colombo"), ("sri-lanka", "galle"), ("sri-lanka", "mirissa"), ("sri-lanka", "weligama"),
    ("sri-lanka", "ella"), ("sri-lanka", "kandy"), ("sri-lanka", "sigiriya"), ("sri-lanka", "nuwara-eliya"),
    ("sri-lanka", "bentota"), ("sri-lanka", "trincomalee"), ("sri-lanka", "arugam-bay"),
    ("uae", "dubai"), ("uae", "abu-dhabi"), ("uae", "sharjah"), ("uae", "ajman"), ("uae", "ras-al-khaimah"),
    ("uae", "fujairah"), ("uae", "umm-al-quwain"),
])
def test_priority_destinations_have_short_live_urls(country, slug):
    response = client.get(f"/destinations/{country}/{slug}")
    assert response.status_code == 200
    assert "built-in method" not in response.text


def test_every_city_district_reference_is_valid():
    for node in REGISTRY.nodes.values():
        if node.get("district"):
            district = REGISTRY.nodes[node.get("district")]
            assert district.type == "district" and district.parent == node.parent


def test_city_sharing_its_emirate_slug_is_presented_on_the_emirate_page():
    city = REGISTRY.nodes["ae-dubai-dubai-city"]
    assert REGISTRY.merged_into_parent(city)
    assert REGISTRY.url(city) == "/destinations/uae/dubai"
    page = client.get("/destinations/uae/dubai").text
    assert 'id="area-dubai-marina"' in page


def test_legacy_three_segment_city_urls_redirect_permanently():
    response = client.get("/destinations/sri-lanka/southern/galle", follow_redirects=False)
    assert response.status_code == 301 and response.headers["location"] == "/destinations/sri-lanka/galle"
    response = client.get("/destinations/dubai", follow_redirects=False)
    assert response.status_code == 301 and response.headers["location"] == "/destinations/uae/dubai"


# --------------------------------------------------------------------------- taxonomy and coverage
def test_taxonomy_ids_are_namespaced_unique_and_cover_legacy_categories():
    assert len(REGISTRY.groups) >= 15
    assert set(CATEGORIES) <= set(LEGACY_MAP)


def test_country_specific_categories_respect_eligibility():
    ae = {c["id"] for g in REGISTRY.groups_for(REGISTRY.nodes["ae"]) for c in g["children"]}
    ma = {c["id"] for g in REGISTRY.groups_for(REGISTRY.nodes["ma"]) for c in g["children"]}
    assert "accommodation.riads" in ma and "accommodation.riads" not in ae
    assert not any(g["id"] == "desert" for g in REGISTRY.groups_for(REGISTRY.nodes["lk"]))


def test_no_coverage_state_claims_live_or_verified_supply():
    states = {cell for row in REGISTRY.coverage_matrix() for cell in row["cells"].values()}
    assert states <= set(COVERAGE_STATES)
    assert "live" not in states and "verified" not in states


def test_category_landing_shows_reference_entries_and_is_noindex():
    page = client.get("/destinations/uae/dubai/yacht-rentals")
    assert page.status_code == 200
    assert "Yacht rentals" in page.text and 'content="noindex, follow"' in page.text
    assert client.get("/destinations/sri-lanka/ella/not-a-category").status_code == 404
    # Desert services are not offered in Sri Lanka, so there is no landing page for them.
    assert client.get("/destinations/sri-lanka/ella/desert-safaris").status_code == 404


# --------------------------------------------------------------------------- statuses and previews
def test_three_level_status_system():
    assert {c.id for c in REGISTRY.markets} == {"ae", "ma", "lk"}
    assert REGISTRY.status(REGISTRY.nodes["es"]) == "planned"
    assert REGISTRY.url(REGISTRY.nodes["es"]) is None
    assert REGISTRY.status(REGISTRY.nodes["es-puerto-banus"]) == "coming_soon"
    assert client.get("/destinations/spain").status_code == 404     # planned: not public


def test_all_requested_coming_soon_destinations_exist():
    expected = {"puerto-banus", "ibiza", "mykonos", "santorini", "saint-tropez", "monaco", "amalfi-coast",
                "lake-como", "bodrum", "bali", "phuket", "koh-samui", "maldives", "singapore", "seychelles",
                "mauritius", "zanzibar", "cape-town", "miami", "tulum", "cancun", "punta-cana"}
    assert set(REGISTRY.previews) == expected


def test_coming_soon_page_is_honest_and_noindex():
    page = client.get("/coming-soon/mykonos")
    assert page.status_code == 200
    text = page.text
    assert "Coming soon" in text and "waitlist" in text.lower()
    assert 'content="noindex, follow"' in text
    main = text.split('id="main"', 1)[1].split("</main>", 1)[0]
    assert "AED" not in main and "Book now" not in main          # no prices, no booking claims
    assert "/coming-soon/mykonos" not in sitemap_text()


def test_destination_directory_separates_live_and_coming_soon():
    page = client.get("/destinations").text
    assert 'id="live"' in page and 'id="coming-soon"' in page
    assert "/coming-soon/bali" in page and "/destinations/morocco" in page


def test_waitlist_json_and_form(monkeypatch):
    security.reset_rate_limits()
    store.init()
    bad = client.post("/api/waitlist", json={"email": "a@example.com", "destination": "bali"})
    assert bad.status_code == 422                                   # consent required
    ok = client.post("/api/waitlist", json={"email": "Guest@Example.com", "destination": "bali", "consent": True,
                                            "interests": ["accommodation", "not-a-group"]})
    assert ok.status_code == 200 and ok.json()["ok"]
    again = client.post("/api/waitlist", json={"email": "guest@example.com", "destination": "bali", "consent": True})
    assert again.json()["already_registered"] is True
    assert client.post("/api/waitlist", json={"email": "x@example.com", "destination": "atlantis",
                                              "consent": True}).status_code == 404
    form = client.post("/coming-soon/seychelles/waitlist", data={"email": "form@example.com", "consent": "on"},
                       follow_redirects=False)
    assert form.status_code == 303 and "joined=1" in form.headers["location"]
    rows = store.waitlist(REGISTRY.previews["bali"].id)
    assert any(row["email"] == "guest@example.com" and "not-a-group" not in row["interests"] for row in rows)


# --------------------------------------------------------------------------- indexing
def test_thin_pages_are_noindex_and_absent_from_sitemap():
    sitemap = sitemap_text()
    thin = REGISTRY.nodes["lk-uva-ella"]
    assert not REGISTRY.indexable(thin)
    assert REGISTRY.url(thin) not in sitemap
    assert 'content="noindex, follow"' in client.get(REGISTRY.url(thin)).text
    assert "/destinations/uae/dubai</loc>" in sitemap


def test_filtered_and_search_views_are_noindex():
    assert 'content="noindex, follow"' in client.get("/explore?q=yacht").text
    assert 'content="noindex, follow"' in client.get("/search").text


def test_registry_api_exposes_hierarchy_without_coverage_detail():
    payload = client.get("/api/destinations").json()
    assert any(row["id"] == "ae-dubai" for row in payload["destinations"])
    assert client.get("/api/taxonomy").json()["groups"]


# --------------------------------------------------------------------------- office management
@pytest.fixture
def office(monkeypatch):
    monkeypatch.setenv("TPO_ADMIN_KEY", "registry-test-key-not-deployed")
    monkeypatch.setenv("TPO_SESSION_SECRET", "registry-test-session-secret-value")
    security.reset_rate_limits()
    client.cookies.clear()
    csrf = client.post("/api/office/login", json={"password": "registry-test-key-not-deployed"}).json()["csrf"]
    yield csrf
    client.cookies.clear()


def test_office_destination_pages_require_a_session():
    client.cookies.clear()
    assert client.get("/office/destinations", follow_redirects=False).status_code == 303
    assert client.post("/office/destinations/ae-dubai", data={"status": "live"}).status_code == 401


def test_office_can_launch_a_coming_soon_destination_and_roll_back(office):
    node_id = REGISTRY.previews["bodrum"].id
    refused = client.post(f"/office/destinations/{node_id}", data={"status": "live"})
    assert refused.status_code == 403                                # no CSRF token
    saved = client.post(f"/office/destinations/{node_id}",
                        data={"csrf": office, "status": "live", "seo_description": "Bodrum, arranged privately."},
                        follow_redirects=False)
    assert saved.status_code == 303
    try:
        node = REGISTRY.nodes[node_id]
        assert REGISTRY.status(node) == "live"
        assert REGISTRY.url(node) == "/destinations/turkiye/bodrum"
        assert client.get("/coming-soon/bodrum", follow_redirects=False).status_code == 301
        assert client.get("/destinations/turkiye/bodrum").status_code == 200
    finally:
        store.save_destination_settings(node_id, {})
        refresh_registry()
    assert REGISTRY.status(REGISTRY.nodes[node_id]) == "coming_soon"
    assert store.admin_audit(5)[0]["entity_id"] == node_id


def test_office_rejects_invalid_settings(office):
    assert client.post("/office/destinations/ae-dubai", data={"csrf": office, "status": "teleported"}).status_code == 422
    assert client.post("/office/destinations/ae-dubai",
                       data={"csrf": office, "image": "https://evil.example/x.jpg"}).status_code == 422


def test_office_can_add_a_new_destination(office):
    response = client.post("/office/destinations", data={
        "csrf": office, "type": "city", "parent": "ma-souss-massa", "slug": "imsouane", "name": "Imsouane",
        "status": "planned"}, follow_redirects=False)
    assert response.status_code == 303
    try:
        assert "ma-souss-massa-imsouane" in REGISTRY.nodes
        assert client.get("/destinations/morocco/imsouane").status_code == 404      # planned stays private
        duplicate = client.post("/office/destinations", data={
            "csrf": office, "type": "city", "parent": "ma-souss-massa", "slug": "agadir", "name": "Agadir again",
            "status": "live"})
        assert duplicate.status_code in (409, 422)
    finally:
        store.remove_custom_destination("ma-souss-massa-imsouane")
        refresh_registry()


def test_office_waitlist_view_and_export(office):
    assert "Waitlist" in client.get("/office/waitlist").text
    export = client.get("/api/office/waitlist.csv")
    assert export.status_code == 200 and export.text.startswith("destination_id,email")


def test_registry_rejects_colliding_custom_slugs():
    with pytest.raises(RegistryError):
        REGISTRY.reload({}, [{"id": "ma-x", "type": "city", "parent": "ma-souss-massa", "slug": "agadir",
                              "name": "Clash", "status": "live"}])
    refresh_registry()


# --------------------------------------------------------------------------- photography slots
def test_live_place_without_a_photo_does_not_borrow_the_country_photo():
    page = client.get("/destinations/morocco/nador").text
    assert "/media/destinations/morocco/hero.jpg\" alt=\"Nador" not in page
    assert 'property="og:image" content="' in page and 'None"' not in page
    assert "/media/destinations/morocco/fes/hero.jpg" in client.get("/destinations/morocco/fes").text


def test_owner_photography_slots_are_picked_up_without_code_changes():
    from app.catalog import BY_ID
    from app.media import MEDIA_ROOT, resolver

    created = []
    try:
        for rel in ("destinations/greece/mykonos/hero.jpg", "categories/marine/jet-skis/hero.jpg",
                    "listings/yachts-azimut-63/image1.jpg", "listings/yachts-azimut-63/image2.jpg"):
            path = MEDIA_ROOT / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            if not path.exists():
                path.write_bytes(b"\xff\xd8\xff")
                created.append(path)
        assert '/media/destinations/greece/mykonos/hero.jpg' in client.get("/coming-soon/mykonos").text
        assert resolver.category_image("marine", "jet-skis") == "/media/categories/marine/jet-skis/hero.jpg"
        assert resolver.hero("water") == "/media/categories/marine/jet-skis/hero.jpg"
        item = BY_ID["yachts-azimut-63"]
        assert resolver.gallery(item)[:2] == ["/media/listings/yachts-azimut-63/image1.jpg",
                                              "/media/listings/yachts-azimut-63/image2.jpg"]
        assert resolver.framed(item)
    finally:
        for path in created:
            path.unlink()
