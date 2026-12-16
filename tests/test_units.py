"""Catalogue, media, concierge, security and store unit tests."""
from __future__ import annotations

import csv
import io
import os
import sys
import tempfile
from datetime import date
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("TPO_DB_PATH", str(Path(tempfile.gettempdir()) / "tpo_unit_tests.sqlite3"))

from app import catalog, concierge, media, reference_data, security, store  # noqa: E402
from app.taxonomy import CATEGORIES, CATEGORY_LABELS, FILTER_FIELDS  # noqa: E402


def test_catalogue_inventory_is_complete_and_unique():
    assert len(catalog.ALL) >= 200
    ids = [item.id for item in catalog.ALL]
    assert len(ids) == len(set(ids)), "catalogue ids must be unique"
    assert sum(len(names) for names in catalog.VENUE_GROUPS.values()) == 81


def test_every_category_has_metadata_and_items():
    for slug, meta in CATEGORIES.items():
        assert slug in CATEGORY_LABELS
        assert meta["filters"], f"{slug} should declare filter fields"
        for field in meta["filters"]:
            assert field in FILTER_FIELDS
        assert catalog.CATEGORY_ITEMS.get(slug), f"{slug} has no catalogue entries"


def test_items_never_claim_confirmed_availability():
    for item in catalog.ALL:
        status = item.status.lower()
        assert any(word in status for word in ("request", "enquir", "confirm"))
        assert item.verified is False
        assert "instant" not in status


def test_media_resolution_and_gallery():
    resolved = [item for item in catalog.ALL if media.resolver.relative_for(item)]
    assert len(resolved) >= 250
    venue = catalog.BY_ID["restaurants-nobu"]
    assert media.resolver.primary(venue).startswith("/media/")
    assert len(media.resolver.gallery(venue)) >= 2
    assert media.resolver.menu(venue).startswith("/media/")
    for item in catalog.ALL[:60]:
        assert media.resolver.primary(item).startswith(
            ("/media/", "/static/", "https://raw.githubusercontent.com"))


def test_venue_without_own_photography_does_not_borrow_another_property():
    hotel = catalog.BY_ID.get("hotels-one-only-the-palm")
    if hotel:
        assert hotel.hotel_file == ""
        assert "one-only-royal-mirage" not in media.resolver.primary(hotel)


def test_facets_are_computed_from_real_data():
    classes = {option["value"] for option in catalog.facet_options("cars", "vehicle_class")}
    assert {"Economy", "Premium", "Electric", "Sport", "SUV"} <= classes
    counted = sum(option["count"] for option in catalog.facet_options("cars", "vehicle_class"))
    with_class = sum(1 for item in catalog.CATEGORY_ITEMS["cars"] if "vehicle_class" in item.facet_values)
    assert counted == with_class


def test_query_filters_and_search():
    assert len(catalog.query_items(category="restaurants", filters={"area": "DIFC"})) >= 3
    assert all(item.category == "restaurants" for item in catalog.query_items(category="restaurants"))
    assert catalog.query_items(category="yachts", search="sunseeker")
    assert catalog.query_items(destination="Sri Lanka")
    ordered = catalog.query_items(category="cars", sort="name")
    assert [item.name for item in ordered] == sorted((item.name for item in ordered), key=str.casefold)


def test_enrichment_from_imported_datasets():
    jet = catalog.BY_ID["jets-cessna-citation-m2"]
    assert jet.spec("Passenger capacity") and jet.price_from
    assert catalog.BY_ID["yachts-azimut-63"].spec("Guest capacity")
    car = catalog.BY_ID["cars-nissan-sunny"]
    assert car.spec("Seats") and car.price_from
    summary = reference_data.summary()
    assert summary["hotels"] >= 20 and summary["aircraft"] >= 8


@pytest.mark.parametrize("text,expected", [
    ("private villa in Sri Lanka for four people on 12 March with transfers", "Sri Lanka"),
    ("yacht for Saturday in Dubai marina for 8 guests", "Dubai"),
    ("dinner in Marrakech next week", "Morocco"),
])
def test_concierge_destination_detection(text, expected):
    assert concierge.parse(text)["destination"] == expected


@pytest.mark.parametrize("text,expected", [
    ("Professional photographer in London for two people", []),
    ("Tickets for a music festival in Paris", []),
    ("Private gallery visit in Doha", []),
    ("A day in Fès", ["Morocco"]),
    ("Kitesurfing in Dakhla for 4 people", ["Morocco"]),
    ("Villa in Tangier", ["Morocco"]),
    ("Riad in Agadir or Essaouira", ["Morocco"]),
    ("Train to Ella", ["Sri Lanka"]),
    ("Ella and I would like a villa in Dubai", ["Dubai"]),
    ("Villa in Dubai for John and Ella", ["Dubai"]),
    ("Hotel in Abu Dhabi for 2 guests", ["Other UAE Emirates"]),
    ("Flights from Dubai to Dakhla", ["Morocco", "Dubai"]),
    ("Yacht in Dubai, then transfers from Dubai to Galle", ["Dubai", "Sri Lanka"]),
])
def test_concierge_matches_whole_place_names(text, expected):
    assert concierge.parse(text)["destinations"] == expected


def test_concierge_destinations_are_options_on_the_enquiry_form():
    source = (Path(__file__).resolve().parents[1] / "app" / "main.py").read_text(encoding="utf-8")
    options = source.split("REQUEST_DESTINATIONS = [", 1)[1].split("]", 1)[0]
    for name in concierge.DESTINATION_SYNONYMS:
        assert f'"{name}"' in options


@pytest.mark.parametrize("text,departure,back", [
    ("10-15 January villa in Marrakech", "2027-01-10", "2027-01-15"),
    ("10\u201315 January", "2027-01-10", "2027-01-15"),
    ("Yacht charter 5 to 8 January", "2027-01-05", "2027-01-08"),
    ("between 10 and 15 January", "2027-01-10", "2027-01-15"),
    ("January 10-15", "2027-01-10", "2027-01-15"),
    ("28 December to 3 January", "2026-12-28", "2027-01-03"),
    ("10-15 January 2028", "2028-01-10", "2028-01-15"),
    ("28 December to 3 January 2028", "2027-12-28", "2028-01-03"),
    ("Villa on 12 March", "2027-03-12", ""),
    ("12 March for 3 nights", "2027-03-12", "2027-03-15"),
    ("30-31 February", "", ""),
    ("2 to 4 people on 12 March", "2027-03-12", ""),
])
def test_concierge_date_ranges(text, departure, back):
    dates = concierge.parse_dates(text, date(2026, 12, 17))
    assert (dates["departure"], dates["return"]) == (departure, back)


def test_waitlist_export_neutralises_formulas():
    store.add_waitlist("csv-guard", "formula@example.com", '=HYPERLINK("http://example.com","x")')
    rows = list(csv.DictReader(io.StringIO(store.waitlist_csv())))
    row = next(entry for entry in rows if entry["email"] == "formula@example.com")
    assert row["name"].startswith("'=")


def test_guest_pages_do_not_show_ai_provider_status():
    templates = Path(__file__).resolve().parents[1] / "templates"
    for name in ("home.html", "concierge.html"):
        assert "concierge_status" not in (templates / name).read_text(encoding="utf-8")


def test_concierge_extracts_services_dates_travellers_budget():
    structure = concierge.parse(
        "I need flights from Dubai and a yacht charter for 6 people on 2026-12-24 with a budget of AED 40,000")
    categories = {entry["category"] for entry in structure["services"]}
    assert {"flights", "yachts"} <= categories
    assert structure["travellers"]["count"] == 6
    assert structure["dates"]["departure"] == "2026-12-24"
    assert structure["budget"]["label"].endswith("40,000")
    assert structure["followups"] == []


def test_concierge_reports_missing_information():
    structure = concierge.parse("Something nice please")
    assert structure["followups"], "the desk should ask for the missing essentials"
    assert concierge.provider_status()["llm_active"] is False


def test_concierge_message_round_trip():
    message = concierge.to_message(concierge.parse("Villa in Sri Lanka for 4 people on 12 March"))
    assert "Structured details confirmed by the client" in message
    assert "Sri Lanka" in message


def test_security_primitives():
    os.environ["TPO_ADMIN_KEY"] = "unit-test-key-please-rotate"
    os.environ["TPO_SESSION_SECRET"] = "unit-test-session-secret-value"
    try:
        assert security.admin_configured() is True
        token = security.issue_session()
        assert security.session_valid(token) is True
        assert security.session_valid(token + "x") is False
        assert security.check_password("unit-test-key-please-rotate") is True
        assert security.check_password("wrong") is False
        security.reset_rate_limits()
        for _ in range(3):
            assert security.rate_limit("unit-bucket", limit=3, window=60) is True
        assert security.rate_limit("unit-bucket", limit=3, window=60) is False
    finally:
        os.environ.pop("TPO_ADMIN_KEY", None)
        os.environ.pop("TPO_SESSION_SECRET", None)


def test_store_roundtrip_and_stats():
    reference = store.create_enquiry(
        {"name": "Unit Test", "email": "unit@example.com", "phone": "", "category": "yachts",
         "item": "Azimut 63", "destination": "Dubai", "date": "2026-12-24", "guests": "6",
         "message": "Please confirm a day charter.", "budget": "AED 10,000"},
        structured={"services": ["yachts"]}, source_route="/unit")
    assert reference.startswith("TPO-")
    assert store.get_enquiry(reference)["status"] == "new"
    assert store.update_fields(reference, {"status": "in_review", "assigned_to": "Advisor A"}) is True
    assert store.get_enquiry(reference)["assigned_to"] == "Advisor A"
    store.add_note(reference, "Operator contacted.")
    assert store.notes_for(reference)
    actions = {event["action"] for event in store.activity_for(reference)}
    assert {"enquiry_received", "status_changed", "note_added"} <= actions
    stats = store.stats()
    assert stats["total"] >= 1 and stats["notes"] >= 1
    assert "Unit Test" in store.export_csv()


def test_export_escapes_formula_injection():
    reference = store.create_enquiry(
        {"name": "=cmd|' /C calc'!A0", "email": "formula@example.com", "message": "Formula test"},
        source_route="/unit")
    rows = [line for line in store.export_csv().splitlines() if reference in line]
    assert rows and "'=cmd" in rows[0]



def test_forwarded_for_is_ignored_unless_proxy_is_trusted(monkeypatch):
    from types import SimpleNamespace

    from app import security

    request = SimpleNamespace(headers={"x-forwarded-for": "1.2.3.4, 10.0.0.9"},
                              client=SimpleNamespace(host="203.0.113.7"))
    monkeypatch.delenv("TPO_TRUST_PROXY", raising=False)
    assert security.client_ip(request) == "203.0.113.7"
    monkeypatch.setenv("TPO_TRUST_PROXY", "true")
    assert security.client_ip(request) == "10.0.0.9"
