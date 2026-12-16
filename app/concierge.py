"""Deterministic natural-language request parsing for the concierge desk.

Turns a free-text brief such as "private villa in Sri Lanka, flights from Dubai for four
people, airport transfers and a yacht for Saturday" into a structured draft that the client
reviews and corrects before submitting.

Deliberately rule based. An LLM adapter can be enabled later through TPO_LLM_PROVIDER;
until then nothing in the interface claims that an AI service is running.
"""
from __future__ import annotations

import os
import re
import unicodedata
from datetime import date, timedelta

from .catalog import CATEGORY_LABELS

# Keys must match REQUEST_DESTINATIONS in app/main.py so the review form can select them. Aliases are lower case
# and unaccented, and only match whole words.
DESTINATION_SYNONYMS: dict[str, list[str]] = {
    "Dubai": ["dubai", "dxb", "emirates", "uae", "jumeirah", "palm jumeirah", "difc", "downtown dubai",
              "dubai marina", "hatta"],
    "Other UAE Emirates": ["abu dhabi", "sharjah", "ajman", "umm al quwain", "ras al khaimah", "fujairah",
                           "al ain", "khor fakkan", "liwa", "jebel jais"],
    "Sri Lanka": ["sri lanka", "colombo", "galle", "cmb", "kandy", "bentota", "mirissa", "ahangama",
                  "sigiriya", "trincomalee", "tea country", "negombo", "dambulla", "nuwara eliya", "hikkaduwa",
                  "unawatuna", "weligama", "tangalle", "jaffna", "arugam bay", "kalpitiya", "anuradhapura",
                  "polonnaruwa", "yala", "udawalawe"],
    "Morocco": ["morocco", "marrakech", "marrakesh", "fes", "fez", "casablanca", "agafay", "sahara",
                "atlas mountains", "dakhla", "tangier", "tanger", "tetouan", "chefchaouen", "asilah",
                "al hoceima", "saidia", "meknes", "ifrane", "rabat", "el jadida", "essaouira", "imlil",
                "ouarzazate", "merzouga", "zagora", "agadir", "taghazout", "taroudant", "laayoune"],
}
# Ella is also a common first name, so it only counts as a place after a word that introduces one.
ELLA_RE = re.compile(r"\b(?:in|to|near|around|visit|visiting|via)\s+(ella)\b(?!\s+(?:and|is|has|will|would)\b)")

CATEGORY_SYNONYMS: dict[str, list[str]] = {
    "restaurants": ["restaurant", "dinner", "lunch", "table", "dining", "michelin", "brunch", "sushi",
                    "omakase", "tasting menu"],
    "nightclubs": ["nightclub", "night club", "club table", "nightlife", "bottle service", "lounge",
                   "after midnight", "party"],
    "beach_clubs": ["beach club", "beach day", "sunbed", "cabana", "pool day", "beach"],
    "dining_entertainment": ["dinner show", "dinner and a show", "theatre restaurant", "entertainment"],
    "hotels": ["hotel", "suite", "resort", "stay", "check in", "check-in", "room"],
    "villas": ["villa", "private house", "residence", "private pool", "estate", "riad"],
    "cars": ["car", "rental", "self drive", "self-drive", "suv", "supercar", "range rover", "tesla",
             "convertible", "vehicle"],
    "chauffeurs": ["chauffeur", "driver", "airport transfer", "transfer", "meet and greet",
                   "pick up", "pickup", "limousine"],
    "flights": ["flight", "flights", "air ticket", "airfare", "business class", "economy class",
                "return flight", "airline"],
    "jets": ["private jet", "private aviation", "charter flight", "jet charter", "light jet",
             "midsize jet", "heavy jet"],
    "yachts": ["yacht", "boat", "charter", "catamaran", "superyacht", "sailing", "sunset cruise"],
    "water": ["jet ski", "jetski", "water sport", "scuba", "diving", "snorkel", "speedboat", "kayak"],
    "desert": ["desert", "dune", "safari", "camel", "quad", "buggy", "hot air balloon", "sandboard"],
    "air": ["helicopter", "skydive", "skydiving", "seaplane", "zipline", "gyrocopter"],
    "wellness": ["spa", "massage", "hammam", "wellness", "yoga", "facial", "retreat", "fitness"],
    "culture": ["museum", "tour", "guide", "heritage", "art tour", "culture", "louvre",
                "grand mosque", "old town", "souk"],
    "events": ["wedding", "birthday", "celebration", "gala", "anniversary", "proposal",
               "baby shower", "corporate event", "private event"],
    "business": ["company formation", "incorporation", "trade licence", "trade license", "free zone",
                 "golden visa", "residency", "relocation", "bank account", "corporate"],
}

PREFERENCE_SYNONYMS: dict[str, list[str]] = {
    "Vegetarian menu": ["vegetarian", "vegan", "plant based"],
    "Halal": ["halal"],
    "Children travelling": ["child", "children", "kids", "toddler", "infant"],
    "Accessibility requirements": ["wheelchair", "accessible", "mobility", "step free", "step-free"],
    "Celebration": ["birthday", "anniversary", "proposal", "engagement", "honeymoon", "celebration"],
    "Privacy & discretion": ["private", "discreet", "discretion", "no photographs", "confidential"],
    "Sunset timing": ["sunset", "golden hour"],
    "Photography": ["photographer", "photo shoot", "photoshoot", "videographer"],
    "Catering": ["catering", "caterer", "chef on board", "canapes", "canapés"],
}

SPECIAL_SYNONYMS: dict[str, list[str]] = {
    "Wheelchair access required": ["wheelchair", "accessible vehicle"],
    "Child seats required": ["child seat", "car seat", "booster"],
    "Excess luggage": ["excess luggage", "golf clubs", "skis", "oversized baggage"],
    "Pet travelling": ["pet travelling", "our dog", "our cat", "travelling with pet"],
    "Medical requirement": ["medical", "medication", "allergy", "allergies", "insulin"],
}

WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
MONTHS = {name: index for index, name in enumerate(
    ["january", "february", "march", "april", "may", "june", "july", "august", "september",
     "october", "november", "december"], start=1)}
NUMBER_WORDS = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
    "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "couple": 2, "dozen": 12,
}


def llm_provider() -> str:
    return os.environ.get("TPO_LLM_PROVIDER", "").strip().lower()


def provider_status() -> dict:
    provider = llm_provider()
    return {
        "mode": "rule-based",
        "provider": provider or "not configured",
        "llm_active": bool(provider),
        "note": "Parsing runs on deterministic rules in this build. No AI provider is called "
                "unless TPO_LLM_PROVIDER is configured and approved.",
    }


def _next_weekday(target: int, today: date) -> date:
    ahead = (target - today.weekday()) % 7
    return today + timedelta(days=ahead or 7)


_MONTH = "|".join(MONTHS)
_FIRST, _LAST = (rf"(?P<{name}>\d{{1,2}})(?:st|nd|rd|th)?" for name in ("d1", "d2"))
_TO = r"\s*(?:-|\u2013|\u2014|to|until|till|through)\s*"
DATE_RANGES = [re.compile(pattern) for pattern in (
    # 28 December to 3 January / 10-15 January / between 10 and 15 January
    rf"\b{_FIRST}(?:\s+(?P<m1>{_MONTH}))?{_TO}"
    rf"{_LAST}\s+(?P<m2>{_MONTH})\b(?:,?\s+(?P<year>20\d\d)\b)?",
    rf"\bbetween\s+(?:the\s+)?{_FIRST}(?:\s+(?P<m1>{_MONTH}))?\s+and\s+(?:the\s+)?"
    rf"{_LAST}\s+(?P<m2>{_MONTH})\b(?:,?\s+(?P<year>20\d\d)\b)?",
    # January 10-15 / December 28 to January 3
    rf"\b(?P<m1>{_MONTH})\s+{_FIRST}{_TO}(?:(?P<m2>{_MONTH})\s+)?"
    rf"{_LAST}\b(?:,?\s+(?P<year>20\d\d)\b)?",
)]


def _date_range(lowered: str, today: date) -> tuple[date, date, str] | None:
    """A stay written as a range, e.g. "10-15 January" or "28 December to 3 January"."""
    for pattern in DATE_RANGES:
        match = pattern.search(lowered)
        if not match:
            continue
        first_month = MONTHS[match["m1"] or match["m2"]]
        last_month = MONTHS[match["m2"] or match["m1"]]
        first, last = (first_month, int(match["d1"])), (last_month, int(match["d2"]))
        if first_month == last_month and first > last:
            continue  # "20 to 5 January" is not a stay we can read safely
        wraps = first > last
        if match["year"]:
            year = int(match["year"]) - wraps  # the written year belongs to the last date
        else:
            year = today.year if first >= (today.month, today.day) else today.year + 1
        try:
            return date(year, *first), date(year + wraps, *last), match.group(0)
        except ValueError:
            continue
    return None


def parse_dates(text: str, today: date | None = None) -> dict:
    """Extract travel dates from phrases such as '12 March', 'Saturday' or 'next week'."""
    today = today or date.today()
    lowered = text.lower()
    found: dict = {"departure": "", "return": "", "note": "", "evidence": ""}

    iso = re.findall(r"\b(\d{4}-\d{2}-\d{2})\b", lowered)
    if iso:
        found["departure"] = iso[0]
        found["evidence"] = iso[0]
        if len(iso) > 1:
            found["return"] = iso[1]
        return found

    period = _date_range(lowered, today)
    if period:
        start, end, evidence = period
        found.update({"departure": start.isoformat(), "return": end.isoformat(), "evidence": evidence})

    months = "|".join(MONTHS)
    day_month = re.search(rf"\b(\d{{1,2}})(?:st|nd|rd|th)?\s+({months})\b", lowered)
    month_day = re.search(rf"\b({months})\s+(\d{{1,2}})(?:st|nd|rd|th)?\b", lowered)
    match = day_month or month_day
    if match and not found["departure"]:
        day = int(match.group(1)) if day_month else int(match.group(2))
        month = MONTHS[match.group(2) if day_month else match.group(1)]
        year = today.year if (month, day) >= (today.month, today.day) else today.year + 1
        try:
            found["departure"] = date(year, month, day).isoformat()
            found["evidence"] = match.group(0)
        except ValueError:
            pass

    if not found["departure"]:
        for index, name in enumerate(WEEKDAYS):
            if re.search(rf"\b(?:next\s+|this\s+)?{name}\b", lowered):
                found["departure"] = _next_weekday(index, today).isoformat()
                found["evidence"] = name
                break
    if not found["departure"]:
        for phrase, offset in (("tonight", 0), ("today", 0), ("tomorrow", 1), ("fortnight", 14),
                               ("in two weeks", 14), ("next week", 7), ("next month", 30)):
            if phrase in lowered:
                found["departure"] = (today + timedelta(days=offset)).isoformat()
                found["evidence"] = phrase
                break
    if not found["departure"] and "weekend" in lowered:
        found["departure"] = _next_weekday(5, today).isoformat()
        found["evidence"] = "weekend"

    if any(word in lowered for word in ("flexible", "anytime", "whenever")):
        found["note"] = "Dates described as flexible"
    nights = re.search(r"\b(\d{1,2})\s*nights?\b", lowered)
    if nights and found["departure"] and not found["return"]:
        found["return"] = (date.fromisoformat(found["departure"]) + timedelta(days=int(nights.group(1)))).isoformat()
        found["note"] = f"{nights.group(1)} nights"
    return found


def parse_travellers(text: str) -> dict:
    lowered = text.lower()
    digits = re.search(r"\b(\d{1,3})\s*(?:people|persons?|guests?|pax|adults?|travell?ers?)\b", lowered)
    if digits:
        return {"count": int(digits.group(1)), "evidence": digits.group(0)}
    for word, value in NUMBER_WORDS.items():
        if re.search(rf"\b{word}\s+(?:people|persons?|guests?|adults?|of us)\b", lowered):
            return {"count": value, "evidence": f"{word} people"}
    family = re.search(r"family of\s+(\d{1,2})", lowered)
    if family:
        return {"count": int(family.group(1)), "evidence": family.group(0)}
    if re.search(r"\bcouple\b|\btwo of us\b|\bmy wife\b|\bmy husband\b", lowered):
        return {"count": 2, "evidence": "couple"}
    return {"count": 0, "evidence": ""}


def parse_budget(text: str) -> dict:
    match = re.search(
        r"(?:budget|around|up to|under|max(?:imum)?|approximately|approx\.?)\s*(?:of\s*)?"
        r"(aed|usd|\$|eur|gbp)?\s*([\d][\d,\.]{1,12})\s*(k|thousand)?",
        text.lower())
    if not match:
        return {"label": "", "evidence": ""}
    currency = (match.group(1) or "").replace("$", "USD").upper()
    try:
        amount = float(match.group(2).replace(",", ""))
    except ValueError:
        return {"label": "", "evidence": ""}
    if match.group(3):
        amount *= 1000
    return {"label": f"{currency or 'AED'} {int(amount):,}", "evidence": match.group(0).strip()}


def _collect(text: str, lexicon: dict[str, list[str]]) -> list[dict]:
    lowered = f" {text.lower()} "
    hits: list[dict] = []
    for label, phrases in lexicon.items():
        for phrase in phrases:
            if re.search(rf"(?<![a-z]){re.escape(phrase)}s?(?![a-z])", lowered):
                hits.append({"value": label, "evidence": phrase})
                break
    return hits


def _fold(text: str) -> str:
    """Lower-case and drop accents, so "Fès" and "fes" match the same alias."""
    decomposed = unicodedata.normalize("NFKD", text.lower())
    return "".join(char for char in decomposed if not unicodedata.combining(char))


def parse_destinations(text: str) -> list[str]:
    """Destinations named in the brief, in order of mention. A place introduced by "from" is where the journey
    starts, so it is listed after the places the client is going to."""
    folded = _fold(text)
    ranked: list[tuple[bool, int, str]] = []
    for name, aliases in DESTINATION_SYNONYMS.items():
        starts = [match.start() for alias in aliases
                  for match in re.finditer(rf"(?<![a-z]){re.escape(alias)}(?![a-z])", folded)]
        if name == "Sri Lanka":
            starts += [match.start(1) for match in ELLA_RE.finditer(folded)]
        if starts:
            ranked.append(min((bool(re.search(r"\bfrom\s+$", folded[:start])), start, name) for start in starts))
    return [name for _, _, name in sorted(ranked)]


def parse(text: str, today: date | None = None) -> dict:
    """Parse a free-text brief into a reviewable structured draft."""
    text = (text or "").strip()
    structure: dict = {
        "text": text,
        "destination": "",
        "destinations": [],
        "dates": parse_dates(text, today),
        "travellers": parse_travellers(text),
        "budget": parse_budget(text),
        "services": [],
        "preferences": [],
        "special_requirements": [],
        "editable": [],
        "followups": [],
        "confidence": {},
    }
    if not text:
        structure["followups"] = ["Describe what you would like arranged, with dates and party size."]
        return structure

    lowered = text.lower()
    destinations = parse_destinations(text)
    structure["destinations"] = destinations
    structure["destination"] = destinations[0] if destinations else ""

    services: list[dict] = []
    for category, aliases in CATEGORY_SYNONYMS.items():
        for alias in aliases:
            if re.search(rf"(?<![a-z]){re.escape(alias)}s?(?![a-z])", lowered):
                if not any(entry["category"] == category for entry in services):
                    services.append({"category": category, "label": CATEGORY_LABELS.get(category, category.title()),
                                     "evidence": alias})
                break
    structure["services"] = services
    structure["preferences"] = _collect(text, PREFERENCE_SYNONYMS)
    structure["special_requirements"] = _collect(text, SPECIAL_SYNONYMS)
    structure["confidence"] = {
        "destination": "high" if destinations else "low",
        "services": "high" if services else "low",
        "dates": "high" if structure["dates"]["evidence"] else "low",
        "travellers": "high" if structure["travellers"]["evidence"] else "low",
        "budget": "high" if structure["budget"]["label"] else "low",
    }

    evidence = [entry["evidence"] for entry in services]
    evidence += [entry["evidence"] for entry in structure["preferences"]]
    evidence += [entry["evidence"] for entry in structure["special_requirements"]]
    structure["editable"] = [
        part.strip(" .,")
        for part in re.split(r"\band\b|\bplus\b|,|;", text)
        if len(part.strip()) > 12 and not any(item and item in part.lower() for item in evidence)
    ][:6]

    followups: list[str] = []
    if not destinations:
        followups.append("Which destination should we plan for?")
    if not structure["dates"]["evidence"]:
        followups.append("What dates or times do you have in mind?")
    if not structure["travellers"]["count"]:
        followups.append("How many travellers should we plan for?")
    if not services:
        followups.append("Which services should we include: dining, stays, transport, aviation or other?")
    if not structure["budget"]["label"]:
        followups.append("Do you have an indicative budget range we should work within?")
    structure["followups"] = followups
    return structure


def to_message(structure: dict) -> str:
    """Render the confirmed structure as the human-readable enquiry body."""
    summary: list[str] = []
    if structure.get("destination"):
        summary.append(f"Destination: {structure['destination']}")
    dates = structure.get("dates") or {}
    if dates.get("departure"):
        window = dates["departure"] + (f" to {dates['return']}" if dates.get("return") else "")
        if dates.get("note"):
            window += f" ({dates['note']})"
        summary.append(f"Dates: {window}")
    if (structure.get("travellers") or {}).get("count"):
        summary.append(f"Travellers: {structure['travellers']['count']}")
    if structure.get("services"):
        summary.append("Services: " + ", ".join(entry["label"] for entry in structure["services"]))
    if (structure.get("budget") or {}).get("label"):
        summary.append(f"Indicative budget: {structure['budget']['label']}")
    if structure.get("preferences"):
        summary.append("Preferences: " + ", ".join(entry["value"] for entry in structure["preferences"]))
    if structure.get("special_requirements"):
        summary.append("Requirements: " + ", ".join(entry["value"] for entry in structure["special_requirements"]))
    lines = [structure.get("text", "").strip()]
    if summary:
        lines += ["", "Structured details confirmed by the client:"] + [f"- {entry}" for entry in summary]
    return "\n".join(lines).strip()


def primary_category(structure: dict) -> str:
    services = structure.get("services") or []
    return services[0]["category"] if services else "concierge"

