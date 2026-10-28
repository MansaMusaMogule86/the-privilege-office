"""Category taxonomy, navigation architecture and filter definitions.

Pure metadata: no catalogue import, so this module can be consumed by the catalogue,
the router, the navigation templates and the concierge parser without cycles.
"""
from __future__ import annotations

# slug, name, world, layout, tagline, listing copy, longer intro, filter fields
_SPECS: list[tuple[str, ...]] = [
    ("restaurants", "Restaurants", "dining", "tables",
     "Private tables, unforgettable kitchens",
     "Private tables, unforgettable kitchens and considered dining.",
     "From DIFC dining rooms to beachfront kitchens, we request, confirm and coordinate the table.",
     "area cuisine tier occasion"),
    ("nightclubs", "Nightclubs & Lounges", "dining", "tables",
     "After dark, properly arranged",
     "Private tables, distinguished venues and after-dark access.",
     "Tables, guest lists and full venue arrangements across the city's most requested rooms.",
     "area music tier occasion"),
    ("beach_clubs", "Beach Clubs", "dining", "tables",
     "Days that end well after sunset",
     "The finest addresses for slow afternoons by the water.",
     "Sunbeds, cabanas, poolside tables and beachside dining across the coast.",
     "area tier occasion vibe"),
    ("dining_entertainment", "Dinner & Shows", "dining", "tables",
     "Dinner, theatre and spectacle",
     "Dinner experiences designed to become stories.",
     "Immersive dining rooms, theatrical service and evenings built around the performance.",
     "area tier occasion"),
    ("hotels", "Hotels & Resorts", "travel", "stays",
     "Find your next remarkable address",
     "Find your next remarkable address.",
     "Suite requests, resort stays and considered upgrades, reviewed against your dates and preferences.",
     "destination area tier property_type"),
    ("villas", "Private Villas", "travel", "stays",
     "Time, privacy and space, entirely your own",
     "Time, privacy and space, entirely your own.",
     "Private residences with staff, security and service standards agreed in advance.",
     "destination bedrooms tier"),
    ("cars", "Car Rentals", "travel", "vehicles",
     "From purposeful arrivals to extraordinary drives",
     "From purposeful arrivals to extraordinary drives.",
     "Luxury, sport, SUV, electric and economy vehicles for daily hire, with optional chauffeur.",
     "vehicle_class brand seats transmission"),
    ("chauffeurs", "Chauffeur & Transfers", "travel", "service",
     "Every arrival deserves attention",
     "Every arrival deserves attention.",
     "Airport meets, executive chauffeurs and full-day private drivers.",
     "destination tier"),
    ("flights", "Flights", "travel", "flight",
     "Every journey should begin beautifully",
     "Every journey should begin beautifully.",
     "Route requests across cabin classes, with fare options only from authorised sources.",
     "tier"),
    ("jets", "Private Aviation", "travel", "jets",
     "Private aviation, accountable coordination",
     "Private aviation with an accountable charter coordinator.",
     "Aircraft categories from light jets to VIP airliners, quoted by licensed operators.",
     "aircraft_class range pax"),
    ("yachts", "Yachts & Charters", "travel", "yachts",
     "The sea, on your own terms",
     "The sea, on your own terms.",
     "Day charters, sunset cruises and multi-day voyages with crew and catering arranged.",
     "length guests charter_length departure"),
    ("water", "Water Sports", "experiences", "activity",
     "Adventure along the water",
     "Adventure along the water.",
     "Jet skis, speedboats, diving and snorkelling with instructors and safety briefings.",
     "activity_type duration"),
    ("desert", "Desert Adventures", "experiences", "activity",
     "The landscape beyond the city",
     "The landscape beyond the city.",
     "Dune drives, camel trails, private camps and sunrise balloon flights.",
     "activity_type duration time_of_day"),
    ("air", "Sky Experiences", "experiences", "activity",
     "Another perspective entirely",
     "Experience the world from another perspective.",
     "Helicopter tours, skydiving, seaplanes and aerial photography flights.",
     "activity_type duration"),
    ("wellness", "Wellness", "experiences", "activity",
     "A quieter kind of luxury",
     "A quieter kind of luxury.",
     "Hammams, spa rituals, private yoga and recovery programmes.",
     "activity_type duration"),
    ("culture", "Culture & Discovery", "experiences", "activity",
     "Places worth knowing",
     "Places worth knowing, experiences worth keeping.",
     "Private guides, museums, heritage sites and art tours with specialist hosts.",
     "activity_type destination duration"),
    ("events", "Events & Celebrations", "experiences", "service",
     "Your occasions, precisely considered",
     "Your occasions, precisely considered.",
     "Private celebrations, weddings, gala dinners and brand launches with full coordination.",
     "event_type destination"),
    ("business", "Business & Relocation", "business", "service",
     "A private office for commercial ambitions",
     "A private office for your commercial ambitions.",
     "Company formation, residency administration and corporate concierge coordination.",
     "service_type destination"),
]

CATEGORIES: dict[str, dict] = {
    slug: {
        "slug": slug, "name": name, "world": world, "layout": layout, "enquiry": slug,
        "tagline": tagline, "copy": copy, "intro": intro, "filters": filters.split(),
    }
    for slug, name, world, layout, tagline, copy, intro, filters in _SPECS
}

CATEGORY_LABELS = {slug: meta["name"] for slug, meta in CATEGORIES.items()}
CATEGORY_COPY = {slug: meta["copy"] for slug, meta in CATEGORIES.items()}

WORLDS = {
    "travel": {"name": "Travel", "tagline": "Flights, stays, vehicles and the sea", "route": "/travel"},
    "experiences": {"name": "Experiences", "tagline": "Desert, water, air, culture and wellbeing", "route": "/experiences"},
    "dining": {"name": "Dining & Nightlife", "tagline": "Tables, clubs, beaches and shows", "route": "/nightlife"},
    "business": {"name": "Business Services", "tagline": "Formation, residency and corporate support", "route": "/business"},
}

FILTER_FIELDS: dict[str, str] = {
    "area": "Area", "cuisine": "Cuisine", "tier": "Category", "occasion": "Occasion",
    "music": "Music", "vibe": "Atmosphere", "destination": "Destination",
    "property_type": "Property type", "bedrooms": "Bedrooms", "vehicle_class": "Vehicle class",
    "brand": "Brand", "seats": "Seats", "transmission": "Transmission",
    "aircraft_class": "Aircraft class", "range": "Range", "pax": "Passengers",
    "length": "Length", "guests": "Guests", "charter_length": "Charter length",
    "departure": "Departure area", "activity_type": "Type", "duration": "Duration",
    "time_of_day": "Time of day", "event_type": "Occasion type", "service_type": "Service",
}

# Sort options offered by the listing pages.
SORTS = {
    "curated": "Our curation",
    "name": "Name A-Z",
    "name-desc": "Name Z-A",
    "destination": "Destination",
}

