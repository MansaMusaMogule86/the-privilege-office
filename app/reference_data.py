"""Reference datasets imported from the source catalogue (see scripts/import_reference_data.py).

Everything in this module is *reference data*, not a confirmed supplier contract. The
catalogue uses it to populate specifications, indicative pricing, inclusions and filter
facets, and the UI labels every derived figure as pending supplier confirmation.

Loads `public/datasets/*.json` when present; every accessor degrades to an empty mapping so
the application runs (without enrichment) even when the datasets were never imported.
"""
from __future__ import annotations

import json
import re
import unicodedata
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "public" / "datasets"

DATASET_FILES = {
    "hotels": "hotels.json",
    "yachts": "yachts.json",
    "aircraft": "aircraft.json",
    "activities": "activities.json",
    "car_sections": "car_sections.json",
    "car_fleet": "car_fleet.json",
    "chauffeur_fleet": "chauffeur_fleet.json",
    "jet_fleet": "jet_fleet.json",
    "yacht_fleet": "yacht_fleet.json",
    "freezones": "freezones.json",
    "airports": "airports.json",
    "venues": "venues.json",
}


def norm(value: str) -> str:
    """Lower-case, accent-free, punctuation-free key used for dataset matching."""
    text = unicodedata.normalize("NFKD", str(value or "")).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


@lru_cache(maxsize=64)
def dataset(name: str):
    path = DATA_DIR / DATASET_FILES.get(name, "")
    if not path or not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return None


def available() -> dict[str, bool]:
    return {name: (DATA_DIR / file).exists() for name, file in DATASET_FILES.items()}


# ---------------------------------------------------------------------------
# Hotels
# ---------------------------------------------------------------------------
@lru_cache(maxsize=1)
def hotels() -> dict[str, dict]:
    rows = dataset("hotels") or []
    out: dict[str, dict] = {}
    for row in rows if isinstance(rows, list) else []:
        keys = {norm(row.get("name", "")), norm(row.get("id", ""))}
        for key in keys:
            if key:
                out[key] = row
    return out


def hotel(name: str) -> dict | None:
    key = norm(name)
    if key in hotels():
        return hotels()[key]
    # tolerate "Atlantis, The Palm" style punctuation differences
    for candidate, row in hotels().items():
        if candidate and (candidate in key or key in candidate) and len(candidate) > 5:
            return row
    return None


# ---------------------------------------------------------------------------
# Aircraft
# ---------------------------------------------------------------------------
@lru_cache(maxsize=1)
def aircraft() -> dict[str, dict]:
    rows = dataset("aircraft") or []
    return {norm(row.get("name", "")): row for row in rows if isinstance(row, dict)}


def aircraft_for(name: str) -> dict | None:
    key = norm(name)
    if key in aircraft():
        return aircraft()[key]
    for candidate, row in aircraft().items():
        if candidate in key or key in candidate:
            return row
    return None


AIRCRAFT_CLASS_LABEL = {
    "light": "Light jet",
    "midsize": "Midsize jet",
    "super-midsize": "Super-midsize jet",
    "heavy": "Heavy jet",
    "airliner": "VIP airliner",
    "turboprop": "Turboprop",
}


# ---------------------------------------------------------------------------
# Yachts
# ---------------------------------------------------------------------------
@lru_cache(maxsize=1)
def yachts() -> dict[str, dict]:
    data = dataset("yachts")
    out: dict[str, dict] = {}
    if isinstance(data, dict):
        for band, rows in data.items():
            for row in rows if isinstance(rows, list) else []:
                record = dict(row)
                record.setdefault("band", band)
                out[norm(row.get("name", ""))] = record
    return out


def yacht(name: str) -> dict | None:
    key = norm(name)
    if key in yachts():
        return yachts()[key]
    for candidate, row in yachts().items():
        if candidate and (candidate in key or key in candidate) and len(candidate) > 4:
            return row
    return None


@lru_cache(maxsize=1)
def yacht_categories() -> list[dict]:
    data = dataset("yacht_fleet") or {}
    rows = data.get("YACHT_CATEGORIES") if isinstance(data, dict) else None
    return rows if isinstance(rows, list) else []


def length_feet(value: str) -> float | None:
    match = re.search(r"(\d+(?:\.\d+)?)\s*(?:ft|feet)?", str(value or ""))
    if not match:
        return None
    try:
        return float(match.group(1))
    except ValueError:
        return None


# ---------------------------------------------------------------------------
# Activities (water sports, desert, air, culture …) with duration pricing
# ---------------------------------------------------------------------------
@lru_cache(maxsize=1)
def activities() -> dict[str, dict]:
    data = dataset("activities")
    out: dict[str, dict] = {}
    if not isinstance(data, dict):
        return out
    for group, rows in data.items():
        for row in rows if isinstance(rows, list) else []:
            record = dict(row)
            record.setdefault("group", group)
            for key in (norm(row.get("name", "")), norm(row.get("source_slug", ""))):
                if key:
                    out.setdefault(key, record)
    return out


def activity(name: str) -> dict | None:
    key = norm(name)
    if key in activities():
        return activities()[key]
    for candidate, row in activities().items():
        if candidate and len(candidate) > 5 and (candidate in key or key in candidate):
            return row
    return None


def price_range(options) -> str:
    """Render a duration/price list as an indicative 'from' note."""
    pairs = option_rows(options)
    if not pairs:
        return ""
    priced = [(row.get("duration", ""), row.get("price_aed")) for row in pairs
              if row.get("duration") and row.get("price_aed")]
    if not priced:
        return ""
    duration, price = min(priced, key=lambda pair: pair[1])
    return f"From AED {int(price):,} · {duration}"


def option_rows(options) -> list[dict]:
    if not isinstance(options, list):
        return []
    return [option for option in options if isinstance(option, dict)]


# ---------------------------------------------------------------------------
# Vehicles
# ---------------------------------------------------------------------------
@lru_cache(maxsize=1)
def car_sections() -> dict[str, dict]:
    """'Nissan Sunny' -> cheapest reference day rate with seats and fuel."""
    data = dataset("car_sections")
    out: dict[str, dict] = {}
    if not isinstance(data, dict):
        return out
    for section, rows in data.items():
        for row in rows if isinstance(rows, list) else []:
            key = norm(f"{row.get('brand', '')} {row.get('model', '')}")
            if not key:
                continue
            record = {
                "brand": row.get("brand", ""), "model": row.get("model", ""),
                "year": row.get("year"), "fuel": row.get("fuel", ""),
                "seats": row.get("seats"), "daily_price_aed": row.get("daily_price_aed"),
                "section": section,
            }
            existing = out.get(key)
            if existing is None or (record["daily_price_aed"] or 10**9) < (existing["daily_price_aed"] or 10**9):
                out[key] = record
    return out


@lru_cache(maxsize=1)
def car_fleet() -> list[dict]:
    data = dataset("car_fleet")
    rows = data.get("CAR_CATEGORIES") if isinstance(data, dict) else None
    out: list[dict] = []
    for group in rows if isinstance(rows, list) else []:
        if not isinstance(group, dict):
            continue
        for item in group.get("items") or []:
            if isinstance(item, dict):
                record = dict(item)
                record.setdefault("category_id", group.get("id"))
                record.setdefault("category_title", group.get("title"))
                out.append(record)
    return out


def car(name: str) -> dict | None:
    key = norm(name)
    if key in car_sections():
        return car_sections()[key]
    for candidate, row in car_sections().items():
        if candidate and (candidate in key or key in candidate):
            return row
    for row in car_fleet():
        label = norm(f"{row.get('brand', '')} {row.get('model', '')}")
        if label and (label in key or key in label):
            return {
                "brand": row.get("brand", ""), "model": row.get("model", ""),
                "year": row.get("year"), "fuel": row.get("fuel", ""),
                "seats": row.get("seats"), "daily_price_aed": row.get("dailyPrice"),
                "section": row.get("category_title", ""),
            }
    return None


@lru_cache(maxsize=1)
def chauffeur_fleet() -> list[dict]:
    data = dataset("chauffeur_fleet")
    if isinstance(data, dict):
        rows = data.get("chauffeurFleet")
        return rows if isinstance(rows, list) else []
    return []


@lru_cache(maxsize=1)
def jet_fleet() -> list[dict]:
    data = dataset("jet_fleet")
    if isinstance(data, dict):
        rows = data.get("jetFleet")
        return rows if isinstance(rows, list) else []
    return []


# ---------------------------------------------------------------------------
# Venues and reference lists
# ---------------------------------------------------------------------------
@lru_cache(maxsize=1)
def venue_coordinates() -> dict[str, dict]:
    data = dataset("venues")
    rows = data.get("VENUE_COORDINATES") if isinstance(data, dict) else None
    return rows if isinstance(rows, dict) else {}


def coordinates_for(key: str) -> dict | None:
    slug = norm(key).replace(" ", "-")
    coords = venue_coordinates()
    if slug in coords:
        return coords[slug]
    compact = slug.replace("-", "")
    for candidate, value in coords.items():
        if candidate.replace("-", "") == compact:
            return value
    return None


def reference_list(name: str, key: str) -> list[str]:
    data = dataset(name)
    rows = data.get(key) if isinstance(data, dict) else None
    return [row for row in rows if isinstance(row, str)] if isinstance(rows, list) else []


def freezones() -> list[dict]:
    data = dataset("freezones")
    rows = data if isinstance(data, list) else (data or {}).get("freezones") if isinstance(data, dict) else []
    return [row for row in rows or [] if isinstance(row, dict)]


def airport_options(limit: int = 80) -> list[dict]:
    rows = dataset("airports") or []
    out: list[dict] = []
    for row in rows if isinstance(rows, list) else []:
        if not isinstance(row, dict):
            continue
        code = row.get("code") or row.get("iata")
        city = row.get("city")
        if code and city:
            out.append({"code": code, "city": city, "country": row.get("country", "")})
    return out[:limit]


def summary() -> dict[str, int]:
    return {
        "hotels": len(hotels()),
        "aircraft": len(aircraft()),
        "yachts": len(yachts()),
        "activities": len(activities()),
        "cars": len(car_sections()),
        "car_fleet": len(car_fleet()),
        "chauffeurs": len(chauffeur_fleet()),
        "jet_fleet": len(jet_fleet()),
        "venue_coordinates": len(venue_coordinates()),
        "airports": len(airport_options(999)),
    }

