"""Editorial content: destinations, membership, trust, mobility guidance and legal pages.

Copy is written for a private office, not an online travel agency: it describes what the
office coordinates and states clearly where something depends on supplier confirmation,
official rules or government decisions.
"""
from __future__ import annotations

DESTINATIONS = [
    {
        "slug": "dubai", "name": "Dubai", "region": "United Arab Emirates",
        "caption": "Where exceptional experiences begin.", "status": "Active enquiries",
        "image": "/media/source/beach_clubs/Nikki_Beach/image1.jpg",
        "intro": "The city we know in detail: dining rooms, beach clubs, private aviation, yachts, vehicles "
                 "and the arrivals that connect them.",
        "sections": [
            {"title": "Dining and nightlife", "route": "/nightlife",
             "copy": "Tables in DIFC, Downtown and Jumeirah, beach clubs on the coast, and after-dark rooms "
                     "where the table matters more than the guest list."},
            {"title": "Sea and sky", "route": "/collections/yachts",
             "copy": "Day charters from Dubai Marina, sunset cruises off the Palm, helicopter flights over the "
                     "skyline and desert evenings beyond the city."},
            {"title": "Arrivals and stays", "route": "/collections/hotels",
             "copy": "Airport meets, executive chauffeurs, hotel suite requests and private residences with "
                     "service agreed in advance."},
        ],
        "notes": "Dubai services are arranged by request. Availability, minimum spends and licensing terms are "
                 "confirmed by each venue or operator before anything is committed.",
    },
    {
        "slug": "sri-lanka", "name": "Sri Lanka", "region": "Indian Ocean",
        "caption": "Private retreats, remarkable landscapes.", "status": "Concierge enquiries",
        "image": "/media/destinations/sri-lanka.jpg",
        "intro": "An island of contrasts: colonial coastal towns, tea country, private villas and a coastline "
                 "that suits slow, considered travel.",
        "sections": [
            {"title": "Coast and villas", "route": "/collections/villas?destination=Sri%20Lanka",
             "copy": "Private residences along the southern coast, from Galle to Mirissa, with staff, security "
                     "and provisioning agreed before arrival."},
            {"title": "Culture and landscape", "route": "/collections/culture?destination=Sri%20Lanka",
             "copy": "Galle Fort, Sigiriya, Kandy and the tea estates with private guides and flexible pacing."},
            {"title": "Wellbeing", "route": "/collections/wellness?destination=Sri%20Lanka",
             "copy": "Ayurvedic programmes, sea-view yoga and recovery stays arranged around your dates."},
        ],
        "notes": "Sri Lankan services are planning references. Local suppliers, licences, rates and availability "
                 "are verified individually before confirmation.",
    },
    {
        "slug": "morocco", "name": "Morocco", "region": "North Africa",
        "caption": "A rich world of heritage and private discovery.", "status": "Expansion market",
        "image": "/media/destinations/morocco.jpg",
        "intro": "Our next market: Marrakech, Fes, the Atlas Mountains and the Agafay desert, handled with the "
                 "same approach as our established destinations.",
        "sections": [
            {"title": "Riads and retreats", "route": "/collections/villas?destination=Morocco",
             "copy": "Private riads and mountain retreats requested against your dates and party size."},
            {"title": "Desert and culture", "route": "/collections/desert?destination=Morocco",
             "copy": "Agafay dinners, Sahara camps, medina guides and Atlas journeys with trusted local hosts."},
            {"title": "Ground handling", "route": "/collections/chauffeurs?destination=Morocco",
             "copy": "Airport meets, private drivers and inter-city transfers arranged end to end."},
        ],
        "notes": "Morocco is offered as a future expansion market. Everything shown is a planning concept until "
                 "supplier agreements are in place.",
    },
]

DESTINATION_BY_SLUG = {entry["slug"]: entry for entry in DESTINATIONS}

MEMBERSHIP = {
    "intro": "A private relationship for clients who value continuity, discretion and a single accountable "
             "office. Terms are being finalised; nothing here is sold or promised as a benefit today.",
    "pillars": [
        {"title": "One relationship",
         "copy": "A named advisor who keeps context across your travel, dining, mobility and business "
                 "requirements."},
        {"title": "Documented approvals",
         "copy": "Every quotation, confirmation and change is recorded in writing, with the difference between "
                 "an enquiry and a confirmation always clear."},
        {"title": "Real partnerships only",
         "copy": "Access that exists: verified suppliers, agreed terms and no imaginary privileges."},
        {"title": "Priority handling",
         "copy": "Requests triaged by our office, with urgent travel handled first once membership operations "
                 "open."},
    ],
    "status": "Registration of interest is open. Membership pricing and benefits are not yet published.",
    "register_route": "/request?category=membership",
}

TRUST = [
    {"title": "Enquiry, quotation, confirmation",
     "copy": "We keep the distinction explicit: a request is a request, a quotation is a price, and a booking "
             "exists only once the supplier confirms it in writing."},
    {"title": "Supplier verification",
     "copy": "Operators, licences and insurance are reviewed before we place a client with a supplier, and "
             "re-checked when terms change."},
    {"title": "Data handled carefully",
     "copy": "Requests are stored in our own database. Passport photographs are processed in your browser and "
             "never uploaded by the photo workspace."},
    {"title": "Human accountability",
     "copy": "Every request reaches a person. Automated acknowledgements never stand in for an advisor's "
             "review."},
]

FAQ = [
    ("Can I book instantly online?",
     "No. This platform is an enquiry and coordination service. Prices, availability and terms are confirmed by "
     "the supplier before you are asked to commit."),
    ("Do you display live flight or hotel prices?",
     "Only where an authorised integration provides them. Until then, routes and properties are researched by "
     "our office and quoted directly."),
    ("How quickly will I hear back?",
     "Requests are triaged during office hours. Urgent travel is prioritised, and every enquiry receives a "
     "reference number immediately so you can follow up."),
    ("Is my passport photo uploaded?",
     "No. The photo workspace crops and checks resolution in your browser only. Nothing is sent to our servers "
     "and no facial features are altered."),
    ("What does a reference number mean?",
     "It confirms we received your request and it is queued for human review. It is not a reservation, a ticket "
     "or a confirmed price."),
]

JOURNAL = [
    {"slug": "arranging-a-dubai-evening", "kicker": "Dining",
     "title": "Arranging a Dubai evening properly",
     "summary": "How timing, seating and one point of contact change an evening more than any list of venues.",
     "body": [
         "The best evenings in Dubai are rarely decided by which venue you choose. They are decided by the "
         "sequence: when you arrive, where you sit, who knows you are coming and what happens if the plan moves.",
         "A table request is not a booking. We confirm the room, the seating preference, the dress code, the "
         "minimum spend and the cancellation terms in writing before you commit to anything.",
         "When you move between a dinner and a late room, we hold the timings and the transport in one place so "
         "a slow service does not strand a reservation elsewhere.",
     ]},
    {"slug": "reading-charter-terms", "kicker": "On the water",
     "title": "Reading a yacht charter quotation",
     "summary": "Fuel, marina fees, crew gratuities and cleaning: what a charter quotation usually excludes.",
     "body": [
         "Charter rates are rarely all-inclusive. Fuel, marina fees, cleaning, catering and crew gratuities are "
         "frequently quoted separately, and they change the commercial picture materially.",
         "Ask for the boarding point, the guest count that determines coastguard clearance and the operator's "
         "weather cancellation policy before comparing two offers.",
         "We prepare a single comparison across operators so the numbers you review are like for like.",
     ]},
    {"slug": "mobility-documents", "kicker": "Mobility",
     "title": "Documents before destinations",
     "summary": "Why entry requirements should be checked against passport, residence and itinerary together.",
     "body": [
         "Entry rules follow nationality, residence status, itinerary and purpose of travel. A ranking table "
         "cannot tell you what applies to your specific trip.",
         "Check the official source for your destination, then let our mobility desk assemble the checklist and "
         "review it with you before you submit an application.",
         "We coordinate documents and appointments. Decisions are always made by the authority, never by us.",
     ]},
]

JOURNAL_BY_SLUG = {entry["slug"]: entry for entry in JOURNAL}

VISA_GUIDANCE = {
    "purpose_options": ["Tourist visa", "Business travel", "Family visit", "Transit", "Long-term residency",
                        "Student visa", "Work permit enquiry"],
    "nationality_options": ["United Arab Emirates", "Sri Lanka", "Morocco", "India", "Pakistan",
                            "United Kingdom", "United States", "France", "Germany", "Saudi Arabia",
                            "China", "Philippines", "Australia", "Canada", "Other"],
    "residence_options": ["United Arab Emirates", "Sri Lanka", "Morocco", "India", "United Kingdom",
                          "United States", "Saudi Arabia", "Other"],
    "document_checklists": [
        {"title": "Passport",
         "items": ["Passport valid for the required period beyond your return date",
                   "Two blank pages for stamps or visas",
                   "Previous visas or expired passports where required"]},
        {"title": "Photographs",
         "items": ["Recent photograph meeting the destination's specification",
                   "Plain background and neutral expression",
                   "No digitally altered or AI-generated identity changes"]},
        {"title": "Supporting documents",
         "items": ["Confirmed itinerary, hotel or host details",
                   "Proof of funds and employment where requested",
                   "Insurance complying with the destination's requirements"]},
        {"title": "Application",
         "items": ["Application form reviewed for consistency",
                   "Appointment or biometrics booked with the official provider",
                   "Fees payable to the authority, not to this office"]},
    ],
    "disclaimer": "This desk prepares and coordinates documents and provides planning guidance. It does not "
                  "issue visas, does not obtain approvals and never guarantees an outcome. Requirements always "
                  "follow the official authority for your destination.",
    "photo_rules": [
        "Photographs must be recent and unedited. We do not alter facial features or generate identity imagery.",
        "Cropping, background replacement and digital enhancement are prohibited by some authorities.",
        "Check the official specification for your destination before submitting any image.",
    ],
}

LEGAL = {
    "privacy": {
        "title": "Privacy notice",
        "status": "Working template pending legal review",
        "body": [
            "This notice describes how The Privilege Office handles personal information submitted through this "
            "website. It is a working template and must be reviewed by qualified counsel before commercial launch.",
            "What we collect: the contact details, travel requirements and preferences you submit in an enquiry "
            "form, along with the reference number assigned to your request.",
            "How we use it: to review and respond to your request, to obtain quotations from suppliers you ask "
            "us to approach, and to keep an operational record of what was agreed.",
            "What we do not do: we do not sell your information, we do not upload passport photographs from the "
            "photo workspace, and we do not take payment card details through this site.",
            "Retention and rights: enquiry records are retained for operational and legal purposes and can be "
            "requested, corrected or deleted by contacting our office, subject to statutory obligations.",
        ],
    },
    "terms": {
        "title": "Terms of service",
        "status": "Working template pending legal review",
        "body": [
            "These terms govern use of this website. They are a working template and must be reviewed by "
            "qualified counsel before commercial launch.",
            "Nature of the service: this platform publishes information and collects enquiries. Submitting an "
            "enquiry creates a request for review. It does not create a booking, a reservation, a visa "
            "application or any payment obligation.",
            "Pricing and availability: any figure shown on this site is indicative reference information from "
            "the source catalogue unless a written quotation from our office states otherwise. Availability, "
            "conditions and terms are always subject to supplier confirmation.",
            "Supplier services: hotels, restaurants, charter operators, rental suppliers, aviation operators and "
            "advisers are independent third parties. Their terms, licences and insurance apply to their services.",
            "Acceptable use: do not submit unlawful content, attempt to access restricted areas or use automated "
            "systems to submit bulk requests.",
        ],
    },
}


