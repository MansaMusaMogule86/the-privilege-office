"""The Privilege Office catalogue.

Built from the imported venue/service reference lists, enriched with the imported
source datasets (public/datasets/*.json) for specifications, indicative pricing and filter
facets.

Honesty rules enforced here:
* `status` never claims availability; it states that the item is arranged by request.
* `verified` is False unless a human has confirmed a supplier relationship.
* Indicative figures carry `price_note` text explaining they require confirmation.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import asdict, dataclass, field

from . import reference_data
from .taxonomy import CATEGORIES, CATEGORY_COPY, CATEGORY_LABELS

VENUE_GROUPS = {
    "restaurants": "1920 Amazonico Amelia Bagatelle Bar_de_Pres Ce_La_Vi Clap CouCou Coya Gal Hakkasan Il_Gattopardo Jumeirah Krasota La_Mar La_Ni_a Ling_Ling Mambaella Nahate Nammos Nazcaa Nobu Opa Ram___Roll Salvaje Sexy_Fish Shanghai_Me Sushi_Samba Tang Tattu Urla Verde Villa_Coconut Woohoo".split(),
    "nightclubs": "Avenue Babylon Blume_Lounge Code Epik Iris Litt Ly-La Nyx Ongaku Ora Palm_Jumeirah Paraiso_Rooftop Rasputine Secret_Room Shanghai_Me Socialista Soho_Garden".split(),
    "beach_clubs": "African_Queen BCH Baoli CasaBlanca_Beach Casa_Amor Drift_Beach Gallery_7_40 Gigi Gitano Ina Kyma Lucky_Fish Maison_De_La_Plage Maison_Revka Nikki_Beach Ninive_Beach Nobu_by_the_beach Playa Sakhalin Surf Terra_Solis Verde_Beach".split(),
    "dining_entertainment": "Adaline Aretha Babylon Billionaire Dream Gatsby Theater".split(),
}

# Location and cuisine detail is recorded only where the source catalogue provides it.
VENUE_DETAILS = {
    "Nobu": ("Japanese", "Atlantis The Palm", "Iconic Japanese-Peruvian cuisine in an intimate setting."),
    "Sexy_Fish": ("Asian", "DIFC", "An elaborate dining room with contemporary Asian cuisine."),
    "Krasota": ("Immersive dining", "DIFC", "A theatrical culinary experience with striking visual storytelling."),
    "Gal": ("Mediterranean", "Palazzo Versace", "Mediterranean dining and striking architecture."),
    "Hakkasan": ("Cantonese", "Atlantis The Palm", "Sophisticated Cantonese dining at an iconic resort."),
    "Nazcaa": ("Peruvian-Japanese", "FIVE Palm Jumeirah", "A contemporary Nikkei experience with a dramatic setting."),
    "Bagatelle": ("French Mediterranean", "Fairmont Sheikh Zayed Road", "An animated evening of French Mediterranean dining."),
    "Coya": ("Peruvian", "DIFC", "Contemporary Peruvian dining and a lively atmosphere."),
    "Amazonico": ("Latin American", "DIFC", "Tropical-inspired dining in the heart of DIFC."),
    "Ling_Ling": ("Asian", "Atlantis The Palm", "Contemporary Asian dining above the Atlantis resort."),
    "La_Mar": ("Peruvian", "Atlantis The Palm", "Nikkei cooking with a waterfront terrace."),
    "Nammos": ("Mediterranean", "Jumeirah Beach", "Aegean dining and beachside service."),
    "Opa": ("Greek", "Fairmont The Palm", "Greek dining with a theatrical service ritual."),
    "Sushi_Samba": ("Japanese-Brazilian", "Palm Jumeirah", "Sushi and Brazilian flavours with skyline views."),
    "Shanghai_Me": ("Chinese", "DIFC", "Modern Shanghai cooking in an Art Deco room."),
    "Verde": ("Italian", "Four Seasons DIFC", "Italian dining in a sweeping garden setting."),
    "CouCou": ("French", "Palm Jumeirah", "Riviera-inspired French dining by the water."),
    "Il_Gattopardo": ("Italian", "DIFC", "Italian cooking with an intimate DIFC terrace."),
    "Ce_La_Vi": ("Mediterranean", "Downtown", "Rooftop dining and skyline views."),
    "Nikki_Beach": ("Beach club", "Pearl Jumeira", "A global beach club known for long afternoons."),
    "Ora": ("Nightclub", "Dubai Marina", "A high-energy room with a resident crowd."),
    "Billionaire": ("Dinner & show", "Downtown", "Contemporary dining with an after-dinner show."),
}

RESTAURANT_DETAILS = VENUE_DETAILS
VENUE_IMAGE_DIRS = VENUE_GROUPS

SERVICE_GROUPS = {
    "hotels": ["Burj Al Arab Jumeirah", "Atlantis The Palm", "Armani Hotel Dubai", "Bulgari Resort Dubai",
               "One&Only The Palm", "The Lana Dubai", "Park Hyatt Dubai", "Raffles Dubai",
               "Four Seasons DIFC", "Address Downtown Dubai", "The Ritz-Carlton DIFC"],
    "villas": ["Palm Jumeirah Signature Villa", "Emirates Hills Private Estate", "Jumeirah Islands Modern Villa",
               "Dubai Hills Fairway Villa", "Private Southern Coast Villa Sri Lanka", "Oceanfront Galle Residence",
               "Private Marrakech Riad"],
    "cars": ["Rolls-Royce Ghost", "Range Rover Autobiography", "Mercedes-Benz G63",
             "Nissan Sunny", "Toyota Yaris", "Kia Picanto", "Hyundai Accent", "Mitsubishi Attrage",
             "Chevrolet Spark", "Renault Symbol", "Suzuki Ciaz", "Toyota Corolla", "Honda Civic",
             "Hyundai Elantra", "Kia Cerato", "Mazda 3", "Nissan Altima", "VW Jetta", "Mercedes C200",
             "BMW 520i", "Audi A6", "Lexus ES350", "Genesis G80", "Volvo S90", "Mercedes E300",
             "BMW 730Li", "Audi A8", "Lexus LS500", "Lamborghini Huracan", "Ferrari F8", "McLaren 720S",
             "Porsche 911 Turbo", "Tesla Model 3", "Tesla Model Y", "Tesla Model S", "BMW i4",
             "Mercedes EQE", "Toyota Land Cruiser", "Nissan Patrol"],
    "yachts": ["Blue Yonder", "Azimut SP", "Volare", "Java Sunseeker 64", "Caliente", "Baia 100 Astro",
               "Fazimut Sky 52", "Azimut Sky 62", "Azimut 63", "Azimut 65", "San Lorenzo 82", "Astra 76",
               "Babbar II", "Babbar", "Thunder", "Sunseeker 116", "Nedship 107", "AK Yacht",
               "Sunseeker Manhattan Yacht", "Azimut Magellano Yacht", "Azimut Magellano", "Sanlorenzo Yacht",
               "Princess Yacht", "Azimut Amie Yacht", "Kona Yacht", "Lana", "Black Pearl", "Tiberias"],
    "jets": ["Cessna Citation M2", "Embraer Phenom 300E", "Hawker 900XP", "Cessna Citation XLS+",
             "Gulfstream G450", "Bombardier Challenger 350", "Dassault Falcon 7X", "Gulfstream G550",
             "Boeing Business Jet"],
    "desert": ["Private Desert Safari", "Evening Desert Safari", "Can-Am Maverick R", "Polaris RZR Dune Buggy",
               "Yamaha Raptor Quad", "Hot Air Balloon Sunrise", "Camel & Horse Riding", "Sandboarding Adventure"],
    "water": ["Yamaha VX Deluxe Jet Ski", "Yamaha JetBlaster", "Yamaha GP HO Jet Ski", "Yamaha FX SVHO Jet Ski",
              "Jetcar Experience", "Scuba Diving", "Snorkelling Charter", "Luxury Speedboat"],
    "air": ["Dubai Skyline Helicopter Tour", "Palm Skydiving Experience", "Gyrocopter Flight",
            "Seaplane Scenic Tour", "Marina Zipline", "Indoor Skydiving"],
    "wellness": ["Royal Hammam Ritual", "Luxury Spa Retreat", "Sound Healing Session", "Private Yoga Session",
                 "Wellness Weekend", "Private Fitness Coach"],
    "culture": ["Museum of the Future", "Louvre Abu Dhabi", "Sheikh Zayed Grand Mosque", "Old Dubai Private Tour",
                "Alserkal Art Tour", "Private City Guide"],
    "events": ["Private Celebration", "Corporate Gala", "Yacht Event", "Wedding Planning", "Brand Launch",
               "VIP Hospitality"],
    "business": ["Business Incorporation", "Free Zone Setup", "Golden Visa Coordination",
                 "Residency Administration", "Corporate Concierge", "Private Client Introductions"],
    "flights": ["Commercial Flights", "Business Class Travel", "First Class Travel", "Multi-city Journeys",
                "Group Air Travel", "Flight Concierge"],
    "chauffeurs": ["Airport Transfer", "Executive Chauffeur", "Full-day Private Driver",
                   "VIP Airport Meet & Greet", "Family Transfer", "Luxury Roadshow"],
}

HOTEL_IMAGES = {
    "Burj Al Arab Jumeirah": "burj-al-arab.jpg", "Atlantis The Palm": "atlantis-the-palm.jpg",
    "Armani Hotel Dubai": "armani-hotel-dubai.jpg", "Bulgari Resort Dubai": "bvlgari-resort-dubai.jpg",
    "The Lana Dubai": "the-lana-dubai.jpg", "Park Hyatt Dubai": "park-hyatt-dubai.jpg",
    "Raffles Dubai": "raffles-dubai.jpg", "Four Seasons DIFC": "four-seasons-difc.jpg",
    "Address Downtown Dubai": "address-downtown.jpg", "The Ritz-Carlton DIFC": "the-ritz-carlton-difc.jpg",
}
# Note: a hotel without a verified picture of its own keeps an editorial fallback rather than
# borrowing another property's photography.

UNSPLASH = {
    "jets": "/media/private-jets/jets-cessna-citation-m2/image1.jpg",
    "cars": "/media/car-rentals/cars-rolls-royce-ghost/image1.jpg",
    "yachts": "/media/yachts/yachts-azimut-63/image1.jpg",
    "villas": "/media/villas/villas-palm-jumeirah-signature-villa/image1.jpg",
    "flights": "/media/flights/flights-business-class-travel/image1.jpg",
    "chauffeurs": "/media/transfers/chauffeurs-executive-chauffeur/image1.jpg",
    "business": "/media/business-services/business-business-incorporation/image1.jpg",
    "air": "/media/activities/air/air-dubai-skyline-helicopter-tour/image1.jpg",
    "desert": "/media/activities/desert/desert-evening-desert-safari/image1.jpg",
    "water": "/media/water-sports/water-yamaha-vx-deluxe-jet-ski/image1.jpg",
    "culture": "/media/activities/culture/culture-museum-of-the-future/image1.jpg",
    "events": "/media/events/events-private-celebration/image1.jpg",
    "wellness": "/media/activities/wellness/wellness-royal-hammam-ritual/image1.jpg",
    "restaurants": "/media/restaurants/Nobu/image1.jpg",
    "nightclubs": "/media/nightclubs/Ora/image1.jpg",
    "beach_clubs": "/media/beach_clubs/Nikki_Beach/image1.jpg",
    "dining_entertainment": "/media/dining_entertainment/Billionaire/image1.jpg",
    "hotels": "/media/hotels/burj-al-arab.jpg",
}


def slug(text: str) -> str:
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", text).strip("-")


def humanize(value: str) -> str:
    replace = {
        "Ce_La_Vi": "CÃ‰ LA VI", "La_Ni_a": "La NiÃ±a", "Ram___Roll": "Ram & Roll",
        "Nobu_by_the_beach": "Nobu by the Beach", "Gallery_7_40": "Gallery 7/40",
    }
    return replace.get(value, value.replace("_", " "))


@dataclass
class Item:
    id: str
    name: str
    category: str
    label: str
    country: str
    location: str
    image: str
    description: str
    source: str
    status: str = "Arranged by request"
    image2: str = ""
    featured: bool = False
    source_dir: str = ""
    hotel_file: str = ""
    area: str = ""
    tier: str = ""
    tags: list[str] = field(default_factory=list)
    specs: list[tuple[str, str]] = field(default_factory=list)
    inclusions: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    duration: str = ""
    capacity: str = ""
    price_note: str = ""
    price_from: str = ""
    options: list[dict] = field(default_factory=list)
    coordinates: dict | None = None
    menu: str = ""
    verified: bool = False

    def dict(self) -> dict:
        return asdict(self)

    @property
    def url(self) -> str:
        return f"/experience/{self.id}"

    def spec(self, label: str) -> str:
        for key, value in self.specs:
            if key.lower() == label.lower():
                return value
        return ""

    @property
    def facet_values(self) -> dict[str, str]:
        """Filter values this item can be matched on."""
        values: dict[str, str] = {}
        if self.area:
            values["area"] = self.area
        if self.tier:
            values["tier"] = self.tier
        values["destination"] = self.country
        for tag in self.tags:
            for key in ("cuisine", "music", "vibe", "activity_type", "event_type", "service_type",
                        "vehicle_class", "aircraft_class", "seats", "transmission", "brand",
                        "bedrooms", "guests", "length", "charter_length", "range", "pax",
                        "duration", "time_of_day", "property_type"):
                if tag.startswith(f"{key}:"):
                    values[key] = tag.split(":", 1)[1]
        values["occasion"] = self.tier
        return values


ALL: list[Item] = []

VENUE_TIER = {
    "restaurants": "Fine dining", "nightclubs": "Nightlife",
    "beach_clubs": "Beach & pool", "dining_entertainment": "Dinner & show",
}
VENUE_LABEL = {
    "restaurants": "Fine dining", "nightclubs": "After dark",
    "beach_clubs": "Beach & pool", "dining_entertainment": "Dinner & show",
}
FEATURED_VENUES = {"Nobu", "Sexy_Fish", "Krasota", "Gal", "Hakkasan", "Nazcaa", "Nikki_Beach", "Ora",
                   "Billionaire", "Ling_Ling", "Nammos"}
VENUE_AREAS = {"DIFC", "Downtown", "Palm Jumeirah", "Dubai Marina", "Jumeirah Beach", "Pearl Jumeira",
               "Atlantis The Palm", "Palazzo Versace", "FIVE Palm Jumeirah", "Fairmont Sheikh Zayed Road",
               "Fairmont The Palm", "Four Seasons DIFC"}


def _venue_items() -> list[Item]:
    items: list[Item] = []
    for category, names in VENUE_GROUPS.items():
        for name in names:
            cuisine, location, description = VENUE_DETAILS.get(
                name, ("", "Dubai", "A requested address in the city. We hold the table request, the "
                                   "timings and every preference in one place."))
            tier = VENUE_TIER[category]
            tags = [f"cuisine:{cuisine}"] if cuisine else []
            tags += [f"occasion:{tier}", f"vibe:{tier}"]
            items.append(Item(
                id=f"{category}-{slug(name)}", name=humanize(name), category=category,
                label=VENUE_LABEL[category], country="Dubai", location=location,
                area=location if location in VENUE_AREAS else "Dubai",
                image=UNSPLASH[category], description=description,
                source="Imported venue reference", source_dir=name, tier=tier, tags=tags,
                featured=name in FEATURED_VENUES, coordinates=reference_data.coordinates_for(slug(name)),
                specs=[("Venue type", VENUE_LABEL[category]), ("Area", location),
                       ("Cuisine", cuisine or "Confirmed on request"),
                       ("Reservation", "Requested on your behalf, subject to venue confirmation")],
                inclusions=["Table or entry request with preferred seating",
                            "Dress code, age policy and minimum spend confirmed before you commit",
                            "Food, beverage and celebration preferences passed to the venue"],
                notes=["Minimum spend, deposits and cancellation terms are set by the venue and "
                       "confirmed in writing before any commitment."],
            ))
    return items


def _hotel_file(name: str, data: dict) -> str:
    """Picture file for a hotel: the source record's own image, else the curated mapping."""
    source_image = data.get("image")
    if isinstance(source_image, str) and source_image:
        return source_image.rsplit("/", 1)[-1]
    return HOTEL_IMAGES.get(name, "")


def _hotel_items() -> list[Item]:
    items: list[Item] = []
    seen: set[str] = set()
    for name in SERVICE_GROUPS["hotels"]:
        data = reference_data.hotel(name) or {}
        city = data.get("city") or "Dubai"
        country = data.get("country") or "United Arab Emirates"
        amenities = [a for a in (data.get("amenities") or []) if isinstance(a, str)]
        price = data.get("price_from")
        currency = data.get("currency", "AED")
        notes = []
        if amenities:
            notes.append("Listed amenities: " + ", ".join(amenities) + ".")
        notes.append("Property amenities and inclusions are re-confirmed by the hotel at quotation.")
        notes.append("Third-party review scores are not displayed because they are not independently verified here.")
        items.append(Item(
            id=f"hotels-{slug(name)}", name=name, category="hotels", label="Hotel & resort",
            country=country, location=data.get("location") or city, area=city,
            image=UNSPLASH["hotels"], hotel_file=_hotel_file(name, data),
            description=data.get("description") or "A requested address where we handle the suite request, "
                                                  "the arrival and every detail in between.",
            source="Imported hotel reference" if data else "Privilege Office reference",
            tier="Five-star" if data.get("stars") == 5 else "Luxury stay",
            tags=[f"property_type:{data.get('badge') or 'Hotel'}"],
            featured=bool(data.get("featured")),
            price_from=f"From {currency} {int(price):,}" if isinstance(price, (int, float)) else "",
            price_note="Indicative nightly rate from the reference catalogue; the property confirms the final rate."
            if isinstance(price, (int, float)) else "",
            specs=[("Destination", f"{city}, {country}"),
                   ("Category", "Five-star property" if data.get("stars") == 5 else "Luxury property")],
            inclusions=["Suite or room request against your dates",
                        "Arrival preferences, transfers and in-room requests",
                        "Upgrade, late check-out or celebration notes passed to the property"],
            notes=notes,
        ))
        seen.add(reference_data.norm(name))
    return items, seen


def _global_hotel_items(seen: set[str]) -> list[Item]:
    items: list[Item] = []
    handled = set(seen)
    for _, data in reference_data.hotels().items():
        name = data.get("name")
        if not name or reference_data.norm(name) in handled:
            continue
        handled.add(reference_data.norm(name))
        city = data.get("city") or ""
        country = data.get("country") or ""
        price = data.get("price_from")
        currency = data.get("currency", "AED")
        items.append(Item(
            id=f"hotels-{slug(name)}", name=name, category="hotels", label="Global reference collection",
            country=country or city, location=data.get("location") or city, area=city,
            image=UNSPLASH["hotels"], hotel_file=_hotel_file(name, data),
            description=data.get("description") or "A reference address in our wider collection, arranged on request.",
            source="Imported hotel reference", tier="Luxury stay", status="By enquiry / unverified supply",
            tags=["property_type:International"],
            price_from=f"From {currency} {int(price):,}" if isinstance(price, (int, float)) else "",
            notes=["International reference address. Availability, rates and terms are confirmed by the property "
                   "before anything is committed."],
        ))
    return items


def _villa_items() -> list[Item]:
    items: list[Item] = []
    for name in SERVICE_GROUPS["villas"]:
        country = "Dubai"
        if "Sri Lanka" in name or "Galle" in name:
            country = "Sri Lanka"
        elif "Marrakech" in name:
            country = "Morocco"
        items.append(Item(
            id=f"villas-{slug(name)}", name=name, category="villas", label="Private residence",
            country=country, location=country, area=country, image=UNSPLASH["villas"],
            description="A private residence arranged with staff, security and service expectations agreed "
                        "in advance of your arrival.",
            source="Imported villa reference", tier="Private villa",
            tags=["property_type:Villa", "bedrooms:On request"],
            specs=[("Property type", "Private villa"), ("Destination", country),
                   ("Bedrooms", "Confirmed on request per residence"),
                   ("Service", "Housekeeping, security and staffing agreed in advance")],
            inclusions=["Residence request against your dates and party size",
                        "Staffing, housekeeping and security requirements agreed before arrival",
                        "Chef, childcare, transfers and provisioning arranged on request"],
            notes=["Bedroom counts, staff levels and house rules are confirmed by the property owner "
                   "before any commitment."],
        ))
    return items


CAR_CLASS_RULES = [
    ({"Lamborghini", "Ferrari", "McLaren", "Porsche"}, "Sport"),
    ({"Rolls-Royce"}, "Luxury"),
    ({"Range Rover", "G63", "Land Cruiser", "Patrol"}, "SUV"),
    ({"Tesla", "i4", "EQE"}, "Electric"),
    ({"Mercedes", "BMW", "Audi", "Lexus", "Genesis", "Volvo"}, "Premium"),
]
CAR_SEATS = {"Sport": 2, "Luxury": 5, "SUV": 5, "Electric": 5, "Premium": 5, "Economy": 5}


def _car_class(name: str) -> str:
    for brands, label in CAR_CLASS_RULES:
        if any(brand.lower() in name.lower() for brand in brands):
            return label
    return "Economy"


def _car_items() -> list[Item]:
    items: list[Item] = []
    for name in SERVICE_GROUPS["cars"]:
        vehicle_class = _car_class(name)
        data = reference_data.car(name) or {}
        brand = data.get("brand") or name.split()[0]
        model = data.get("model") or " ".join(name.split()[1:]) or name
        seats = data.get("seats") or CAR_SEATS.get(vehicle_class, 5)
        fuel = data.get("fuel") or ("Electric" if vehicle_class == "Electric" else "Petrol")
        daily = data.get("daily_price_aed")
        price_from = f"From AED {int(daily):,} per day" if isinstance(daily, (int, float)) else ""
        specs = [("Class", vehicle_class), ("Brand", brand), ("Model", model), ("Seats", str(seats)),
                 ("Transmission", "Automatic"), ("Fuel", fuel)]
        if data.get("year"):
            specs.append(("Reference year", str(data["year"])))
        notes = ["Insurance excess, deposit and mileage terms are set by the rental supplier and confirmed "
                 "in writing before you commit."]
        if price_from:
            notes.append("Daily rate is an indicative reference from the source catalogue, not a quotation.")
        items.append(Item(
            id=f"cars-{slug(name)}", name=name, category="cars", label=f"{vehicle_class} car",
            country="Dubai", location="Dubai", area="Dubai", image=UNSPLASH["cars"],
            description=f"{name} arranged for daily hire in Dubai, with delivery, collection and an "
                        f"optional chauffeur.",
            source="Imported car reference" if data else "Privilege Office reference",
            tier=vehicle_class,
            tags=[f"vehicle_class:{vehicle_class}", f"brand:{brand}", f"seats:{seats}",
                  "transmission:Automatic"],
            specs=specs, price_from=price_from,
            price_note="Indicative daily rate; the rental supplier confirms availability and price."
            if price_from else "",
            capacity=f"{seats} seats",
            inclusions=["Daily or weekly hire with delivery to your address",
                        "Optional chauffeur, child seats and additional drivers",
                        "Airport collection and cross-emirate return on request"],
            notes=notes,
        ))
    return items


def _length_bucket(feet: float | None) -> str:
    if feet is None:
        return "Confirmed on request"
    if feet < 60:
        return "Under 60 ft"
    if feet < 90:
        return "60 â€“ 90 ft"
    if feet < 120:
        return "90 â€“ 120 ft"
    return "120 ft and above"


def _guest_bucket(capacity: int | None) -> str:
    if not capacity:
        return "Confirmed on request"
    if capacity <= 10:
        return "Up to 10 guests"
    if capacity <= 20:
        return "11 â€“ 20 guests"
    if capacity <= 40:
        return "21 â€“ 40 guests"
    return "40+ guests"


def _yacht_items() -> list[Item]:
    items: list[Item] = []
    for name in SERVICE_GROUPS["yachts"]:
        data = reference_data.yacht(name) or {}
        feet = reference_data.length_feet(data.get("length"))
        capacity = data.get("capacity")
        hourly = data.get("price_per_hour_aed")
        price_from = f"From AED {int(hourly):,} per hour" if isinstance(hourly, (int, float)) else ""
        specs = [("Length", data.get("length") or "Confirmed on request"),
                 ("Guest capacity", f"{capacity} guests" if capacity else "Confirmed on request"),
                 ("Crew", "Captain and crew included" if feet and feet >= 55 else "Captain included"),
                 ("Departure", "Dubai Marina, Jumeirah or Palm Jumeirah berths"),
                 ("Home port", "Dubai")]
        items.append(Item(
            id=f"yachts-{slug(name)}", name=name, category="yachts", label="Yacht charter",
            country="Dubai", location="Dubai", area="Dubai Marina", image=UNSPLASH["yachts"],
            description=f"{name} for private day charters, sunset cruises and multi-day voyages, with crew "
                        f"and provisioning arranged around your plans.",
            source="Imported yacht reference" if data else "Privilege Office reference",
            tier=data.get("band", "Charter").title() if data.get("band") else "Charter",
            capacity=f"{capacity} guests" if capacity else "",
            duration="Minimum 2 hours Â· half-day (4h) Â· full-day (8h)",
            price_from=price_from,
            price_note="Indicative hourly rate from the reference catalogue; the operator confirms the final "
                       "charter rate, fuel and marina fees." if price_from else "",
            tags=[f"length:{_length_bucket(feet)}", f"guests:{_guest_bucket(capacity)}",
                  "charter_length:Sunset cruise (2â€“3 hours)", "charter_length:Half-day (4 hours)",
                  "charter_length:Full day (8 hours)", "departure:Dubai Marina",
                  "departure:Palm Jumeirah", "departure:Jumeirah"],
            specs=specs,
            inclusions=["Private charter with captain and crew",
                        "Cool boxes, ice, water and soft drinks as standard",
                        "Catering, DJ, photographer and water toys arranged on request"],
            notes=["Fuel surcharges, marina fees, cleaning and catering are quoted separately and confirmed "
                   "by the operator.",
                   "Boarding names and ages are shared with the operator for coastguard clearance."],
            options=[{"duration": "2 hours", "label": "Sunset cruise"},
                     {"duration": "4 hours", "label": "Half-day charter"},
                     {"duration": "8 hours", "label": "Full-day charter"}],
        ))
    return items


def _jet_items() -> list[Item]:
    items: list[Item] = []
    for name in SERVICE_GROUPS["jets"]:
        data = reference_data.aircraft_for(name) or {}
        category = reference_data.AIRCRAFT_CLASS_LABEL.get(str(data.get("category")), "Aircraft category on request")
        capacity = data.get("capacity")
        range_km = data.get("range_km")
        hourly = data.get("price_from_hour")
        price_from = f"From USD {int(hourly):,} per flight hour" if isinstance(hourly, (int, float)) else ""
        features = [f for f in (data.get("features") or []) if isinstance(f, str)]
        routes = [r for r in (data.get("popular_routes") or []) if isinstance(r, str)]
        specs = [("Aircraft class", category),
                 ("Manufacturer", data.get("manufacturer") or name.split()[0]),
                 ("Passenger capacity", f"{capacity} passengers" if capacity else "Confirmed on request")]
        if range_km:
            specs.append(("Range", f"{int(range_km):,} km"))
        if data.get("speed_kmh"):
            specs.append(("Cruise speed", f"{int(data['speed_kmh']):,} km/h"))
        specs.append(("Operator", "Licensed operator assigned by our aviation desk"))
        notes = ["Aircraft availability, operator certification and final pricing are confirmed by the licensed "
                 "operator before any charter is agreed.",
                 "Catalogue aircraft are planning categories, not confirmed inventory."]
        if features:
            notes.append("Typical cabin features: " + ", ".join(features) + ".")
        items.append(Item(
            id=f"jets-{slug(name)}", name=name, category="jets", label=category, country="Dubai",
            location=data.get("ideal_for") or "Dubai", area="Dubai", image=UNSPLASH["jets"],
            description=data.get("ideal_for") or f"{name} charter enquiries coordinated through licensed operators.",
            source="Imported aviation reference" if data else "Privilege Office reference",
            tier=category, capacity=f"{capacity} passengers" if capacity else "",
            duration="Charter quoted per flight hour or per leg",
            price_from=price_from,
            price_note="Indicative hourly rate from the reference catalogue; the operator confirms the final "
                       "charter quote including positioning and handling." if price_from else "",
            tags=[f"aircraft_class:{category}",
                  f"pax:{'Up to 8 passengers' if (capacity or 0) <= 8 else '9 passengers and above'}",
                  f"range:{'Up to 3,000 km' if (range_km or 0) <= 3000 else '3,000 km and above'}"],
            specs=specs,
            inclusions=["Route enquiry reviewed by our aviation desk",
                        "Operator options with certification and insurance checks",
                        "Ground handling, catering and onward transfers arranged on request"],
            notes=notes,
            options=[{"label": route} for route in routes],
        ))
    return items


ACTIVITY_META = {
    "water": {"label": "Water activity", "duration": "30 minutes to a full day",
              "inclusions": ["Equipment, safety briefing and life jackets",
                             "Licensed instructor or skipper",
                             "Photography and video on request"],
              "notes": ["Swimming ability and age limits are confirmed before booking.",
                        "Waterborne activities are rescheduled by the operator in poor conditions."]},
    "desert": {"label": "Desert experience", "duration": "Evening (4â€“6 hours) or sunrise",
               "inclusions": ["Private 4x4 or quad with guide", "Refreshments in the desert",
                              "Photography points and a dune briefing"],
               "notes": ["Age and medical restrictions apply to dune driving and quad biking.",
                         "Timings shift with the season and are confirmed the day before."]},
    "air": {"label": "Aerial experience", "duration": "12 minutes to a half day",
            "inclusions": ["Certified pilot or jumpmaster", "Safety briefing and equipment",
                           "Photo or video package on request"],
            "notes": ["Weight and age limits apply and are reconfirmed with the operator.",
                      "Flights are weather dependent and may be rescheduled."]},
    "wellness": {"label": "Wellness appointment", "duration": "60 to 180 minutes",
                 "inclusions": ["Private treatment room or residence visit",
                                "Qualified therapist and treatment consultation",
                                "Follow-up recovery recommendations"],
                 "notes": ["Medical conditions and allergies are discussed before treatment.",
                           "Residence visits depend on equipment and space requirements."]},
    "culture": {"label": "Guided discovery", "duration": "Half day or full day",
                "inclusions": ["Private licensed guide", "Entry tickets where applicable",
                               "Transport and refreshments arranged on request"],
                "notes": ["Opening hours, prayer times and closures change seasonally and are confirmed "
                          "before your visit.",
                          "Ticket availability is subject to the venue."]},
}

SERVICE_META = {
    "events": {"label": "Event service", "duration": "Planning lead time advised",
               "inclusions": ["Venue and production shortlist", "Supplier coordination and timings",
                              "Guest logistics and hospitality planning"],
               "notes": ["Budgets, guest numbers and venue terms are agreed in writing before suppliers "
                         "are contracted."]},
    "business": {"label": "Business service", "duration": "Timeline confirmed at consultation",
                 "inclusions": ["Document checklist and eligibility review",
                                "Coordination with licensed advisers and authorities",
                                "Progress updates at each stage"],
                 "notes": ["Government fees and approval decisions rest solely with the relevant authority.",
                           "This is coordination and document preparation, not legal advice."]},
    "flights": {"label": "Flight service", "duration": "Quoted per itinerary",
                "inclusions": ["Route and cabin research", "Fare options from authorised sources",
                               "Seat, meal and baggage requests"],
                "notes": ["No live airfare or inventory is displayed in this build; fares are provided by "
                          "authorised sources only."]},
    "chauffeurs": {"label": "Chauffeur service", "duration": "Hourly, transfer or full day",
                   "inclusions": ["Professional chauffeur and vehicle", "Flight monitoring for arrivals",
                                  "Meet-and-greet in the arrivals hall on request"],
                   "notes": ["Waiting time and additional stops are billed by the operator and disclosed "
                             "before confirmation."]},
}


def _activity_items(category: str) -> list[Item]:
    meta = ACTIVITY_META[category]
    items: list[Item] = []
    for name in SERVICE_GROUPS[category]:
        data = reference_data.activity(name) or {}
        options = reference_data.option_rows(data.get("options"))
        price_from = reference_data.price_range(options)
        activity_type = data.get("type") or name.split()[0]
        specs = [("Type", activity_type), ("Duration", meta["duration"]),
                 ("Group size", "Private arrangement")]
        if data.get("group"):
            specs.append(("Reference group", str(data["group"]).replace("_", " ")))
        items.append(Item(
            id=f"{category}-{slug(name)}", name=name, category=category, label=meta["label"],
            country="Dubai", location="Dubai", area="Dubai", image=UNSPLASH[category],
            description=f"{name} arranged privately, with timings, transfers and equipment handled by our office.",
            source="Imported activity reference" if data else "Privilege Office reference",
            tier=activity_type, duration=meta["duration"], price_from=price_from,
            price_note="Indicative price from the reference catalogue; the operator confirms the final rate "
                       "for your date and group." if price_from else "",
            tags=[f"activity_type:{activity_type}", "time_of_day:Daytime"],
            specs=specs, inclusions=meta["inclusions"], notes=meta["notes"],
            options=[{"duration": str(option.get("duration", "")), "label": "",
                      "price": f"AED {int(option['price_aed']):,}"}
                     for option in options if option.get("price_aed")],
        ))
    return items


def _service_items(category: str) -> list[Item]:
    meta = SERVICE_META[category]
    items: list[Item] = []
    for name in SERVICE_GROUPS[category]:
        data: dict = {}
        if category == "chauffeurs":
            for row in reference_data.chauffeur_fleet():
                if not isinstance(row, dict):
                    continue
                label = reference_data.norm(row.get("name", "") or row.get("title", ""))
                if label and (label in reference_data.norm(name) or reference_data.norm(name) in label):
                    data = row
                    break
        specs = [("Service type", name), ("Duration", meta["duration"]), ("Coverage", "Dubai & UAE")]
        for key, label in (("vehicle", "Vehicle"), ("seats", "Seats"), ("hourly_aed", "Hourly rate"),
                           ("price_aed", "Indicative price")):
            value = data.get(key)
            if value in (None, ""):
                continue
            specs.append((label, f"AED {value:,}" if "aed" in key and isinstance(value, (int, float))
                          else str(value)))
        description = data.get("description")
        items.append(Item(
            id=f"{category}-{slug(name)}", name=name, category=category, label=meta["label"],
            country="Dubai", location="Dubai", area="Dubai", image=UNSPLASH[category],
            description=description if isinstance(description, str)
            else f"{name} coordinated by our office, with commercial terms confirmed before you commit.",
            source="Privilege Office service design", tier=name, duration=meta["duration"],
            tags=[f"service_type:{name}", f"event_type:{name}" if category == "events" else "service_type:Office"],
            specs=specs, inclusions=meta["inclusions"], notes=meta["notes"],
        ))
    return items


REGIONAL_CANDIDATES = {
    "Sri Lanka": {
        "hotels": ["Colombo Luxury Hotel", "South Coast Boutique Resort", "Tea Country Boutique Lodge",
                   "Sigiriya Heritage Stay"],
        "villas": ["Galle Oceanfront Villa", "Bentota Private Pool Residence", "Ahangama Surf Villa",
                   "Mirissa Cliffside Villa"],
        "cars": ["Premium SUV with Driver Sri Lanka", "Private Coastal Road Trip"],
        "chauffeurs": ["Bandaranaike Airport Meet & Greet", "Colombo Executive Chauffeur",
                       "Private Island Transfer"],
        "water": ["Mirissa Private Whale-Watching Charter", "South Coast Surf Experience",
                  "Trincomalee Snorkeling"],
        "culture": ["Galle Fort Private Guide", "Sigiriya Cultural Experience", "Kandy Heritage Tour",
                    "Tea Estate Private Visit"],
        "wellness": ["Ayurvedic Wellness Retreat", "Private Yoga by the Sea"],
        "events": ["Beachside Private Celebration", "Private Chef Villa Dining"],
    },
    "Morocco": {
        "hotels": ["Marrakech Private Riad Stay", "Atlas Mountains Boutique Retreat"],
        "villas": ["Marrakech Garden Villa"],
        "culture": ["Marrakech Medina Private Guide", "Fes Cultural Discovery", "Atlas Mountains Scenic Journey"],
        "desert": ["Agafay Private Dinner", "Sahara Luxury Camp"],
        "wellness": ["Traditional Moroccan Hammam Experience"],
        "chauffeurs": ["Marrakech Airport Meet & Greet"],
    },
}

REGIONAL_IMAGES = {
    "Sri Lanka": "/media/activities/culture/culture-sri-lanka-galle-fort-private-guide/image1.jpg",
    "Morocco": "/media/activities/culture/culture-morocco-marrakech-medina-private-guide/image1.jpg",
}


def _regional_items() -> list[Item]:
    items: list[Item] = []
    for country, groups in REGIONAL_CANDIDATES.items():
        for category, names in groups.items():
            for name in names:
                if any(item.name == name and item.country == country for item in items):
                    continue
                items.append(Item(
                    id=f"{category}-{slug(country)}-{slug(name)}", name=name, category=category,
                    label=CATEGORY_LABELS.get(category, "Proposed service"), country=country,
                    location=country, area=country,
                    image=REGIONAL_IMAGES[country],
                    description="A privately quoted experience. Our office verifies suppliers, pricing and "
                                "suitability before confirming any arrangement.",
                    source="Privilege Office destination concept",
                    status="By enquiry / unverified supply", tier="By enquiry",
                    tags=[f"destination:{country}"],
                    specs=[("Destination", country), ("Supplier status", "Verified at quotation"),
                           ("Availability", "Requested on your behalf")],
                    inclusions=["Requirement brief reviewed by our office",
                                "Supplier verification and quotation",
                                "On-trip coordination and escalation contact"],
                    notes=["This destination service is a planning concept. Local suppliers, licences and "
                           "terms are verified before any arrangement is confirmed."],
                ))
    return items


def _build() -> list[Item]:
    items = _venue_items()
    hotel_items, seen = _hotel_items()
    items += hotel_items
    items += _global_hotel_items(seen)
    items += _villa_items()
    items += _car_items()
    items += _yacht_items()
    items += _jet_items()
    for category in ("water", "desert", "air", "wellness", "culture"):
        items += _activity_items(category)
    for category in ("events", "business", "flights", "chauffeurs"):
        items += _service_items(category)
    items += _regional_items()
    unique: dict[str, Item] = {}
    for item in items:
        unique.setdefault(item.id, item)
    return list(unique.values())


ALL = _build()
BY_ID: dict[str, Item] = {item.id: item for item in ALL}

CATEGORY_ITEMS: dict[str, list[Item]] = {}
for _item in ALL:
    CATEGORY_ITEMS.setdefault(_item.category, []).append(_item)

GROUP_META = {
    "restaurants": ("01", "The dining room"), "nightclubs": ("02", "After dark"),
    "beach_clubs": ("03", "By the water"), "dining_entertainment": ("04", "Dinner and a show"),
    "hotels": ("05", "Where you stay"), "villas": ("06", "Entirely private"),
    "cars": ("07", "On the road"), "chauffeurs": ("08", "Your driver"),
    "flights": ("09", "In the air"), "jets": ("10", "Private aviation"),
    "yachts": ("11", "On the sea"), "water": ("12", "Water sports"),
    "desert": ("13", "Desert"), "air": ("14", "Sky experiences"),
    "wellness": ("15", "Wellbeing"), "culture": ("16", "Culture"),
    "events": ("17", "Celebrations"), "business": ("18", "Business"),
}

GROUPS = [
    {
        "slug": slug_name,
        "name": CATEGORY_LABELS[slug_name],
        "description": CATEGORY_COPY[slug_name],
        "tagline": CATEGORIES[slug_name]["tagline"],
        "world": CATEGORIES[slug_name]["world"],
        "count": len(CATEGORY_ITEMS.get(slug_name, [])),
        "image": UNSPLASH.get(slug_name, UNSPLASH["restaurants"]),
        "index": GROUP_META.get(slug_name, ("", ""))[0],
        "kicker": GROUP_META.get(slug_name, ("", ""))[1],
        "layout": CATEGORIES[slug_name]["layout"],
    }
    for slug_name in CATEGORY_LABELS
    if CATEGORY_ITEMS.get(slug_name)
]


def world_groups(world: str) -> list[dict]:
    return [group for group in GROUPS if group["world"] == world]


def facet_options(category: str, field: str) -> list[dict]:
    """Options and item counts for a filter field, computed from real catalogue data."""
    counts: dict[str, int] = {}
    for item in CATEGORY_ITEMS.get(category, []):
        value = item.facet_values.get(field)
        if value:
            counts[value] = counts.get(value, 0) + 1
    return [{"value": value, "count": count}
            for value, count in sorted(counts.items(), key=lambda row: (-row[1], row[0]))]


def query_items(category: str = "", destination: str = "", search: str = "",
                filters: dict[str, str] | None = None, sort: str = "curated") -> list[Item]:
    """Filter and sort the catalogue. Unknown filter values simply match nothing."""
    filters = {key: value for key, value in (filters or {}).items() if value}
    needle = search.strip().casefold()
    results: list[Item] = []
    for item in ALL:
        if category and item.category != category:
            continue
        if destination and destination not in ("All", "") and item.country != destination:
            continue
        if filters:
            values = item.facet_values
            if any(values.get(field) != value for field, value in filters.items()):
                continue
        if needle:
            haystack = " ".join([item.name, item.label, item.location, item.area, item.country,
                                 item.description, " ".join(item.tags)]).casefold()
            if not all(term in haystack for term in needle.split()):
                continue
        results.append(item)
    if sort == "name":
        results.sort(key=lambda item: item.name.casefold())
    elif sort == "name-desc":
        results.sort(key=lambda item: item.name.casefold(), reverse=True)
    elif sort == "destination":
        results.sort(key=lambda item: (item.country, item.name.casefold()))
    elif sort == "featured":
        results.sort(key=lambda item: (not item.featured, item.name.casefold()))
    return results


def search_items(search: str, limit: int = 12) -> list[Item]:
    return query_items(search=search)[:limit]


def featured(category: str, limit: int = 4, country: str = "") -> list[Item]:
    pool = [item for item in CATEGORY_ITEMS.get(category, []) if not country or item.country == country]
    return ([item for item in pool if item.featured] + [item for item in pool if not item.featured])[:limit]


def picks(keys: list[str]) -> list[Item]:
    return [BY_ID[key] for key in keys if key in BY_ID]


HOME_FEATURED = picks(["restaurants-nobu", "restaurants-sexy-fish", "restaurants-krasota", "restaurants-gal"])
EDITOR_PICKS = picks(["restaurants-nobu", "nightclubs-ora", "beach_clubs-nikki-beach",
                      "dining_entertainment-billionaire"])
AVIATION_PICKS = featured("jets", 4)
YACHT_PICKS = featured("yachts", 4)
DINING_PICKS = featured("restaurants", 6)
STAY_PICKS = CATEGORY_ITEMS.get("hotels", [])[:6]
EXPERIENCE_PICKS = (
    CATEGORY_ITEMS.get("desert", [])[:2]
    + CATEGORY_ITEMS.get("air", [])[:2]
    + CATEGORY_ITEMS.get("water", [])[:2]
)

COUNTS = {
    "total": len(ALL),
    "venues": sum(len(names) for names in VENUE_GROUPS.values()),
    "categories": len(CATEGORY_ITEMS),
    "destinations": len({item.country for item in ALL}),
    "featured": sum(1 for item in ALL if item.featured),
}


def menu_hint(item: Item) -> str:
    """Compact meta line used on cards, derived from real item data only."""
    parts = [part for part in (item.capacity, item.spec("Length"), item.spec("Seats"),
                              item.spec("Aircraft class"), item.duration) if part]
    return " Â· ".join(parts[:2])










