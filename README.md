# THE PRIVILEGE OFFICE

**A new premium concierge and travel platform, built from scratch.**

This project is a **runnable full-stack concierge enquiry website**, with a new design inspired by the supplied Privilege Office identity and a DALC-derived services directory. It is **not** a supplier-connected instant booking agency. That distinction is intentional: all bookings remain unconfirmed until a human verifies availability and terms.

## Start in minutes

Requires Python 3.11+.

```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python -m app.main
```

Open **http://localhost:8000**. You can browse, search, submit enquiries and inspect the API without registering with a third-party service.

Windows PowerShell:

```powershell
py -m venv .venv
.venv\\Scripts\\Activate.ps1
pip install -r requirements.txt
python -m app.main
```

Enquiries are written to `data/privilege.sqlite3`. For first local use, the database is automatically created.

## Private office dashboard

Configure these environment variables before running the server:

```text
TPO_ADMIN_KEY=<long unique password>
TPO_SESSION_SECRET=<long random value>
TPO_SECURE_COOKIES=false
```

Use `TPO_SECURE_COOKIES=true` on an HTTPS production site. Then open **http://localhost:8000/office**. Without configured secrets the dashboard is intentionally disabled. No credentials are packaged in the repository.

## Docker

```bash
cp .env.example .env
# Edit .env to set unique administrative secrets
# For a TLS-terminated production deployment, set secure cookie mode to true in docker-compose as well.
docker compose up --build
```

The compose file mounts a persistent volume for SQLite. Keep a secure backup; do not place the database in a publicly served directory.

## What is inside

- **268 curated/reference entries in 18 service collections:** restaurants, beach clubs, nightlife, dining entertainment, flights, hotels, villas, cars, yachts, jets, chauffeurs, desert, water, air, wellness, culture, events and business.
- **Original DALC references:** 81 restaurants and nightlife/venue records with verified source image paths, plus selected DALC transport/experience names.
- **Destination-first architecture:** Dubai, Sri Lanka and planned Morocco expansion.
- **Functional request intake:** sitewide concierge overlay, service-specific enquiries, flight/jet charter enquiry forms, visa guidance intake, secure origin checks, throttling, consent, SQLite persistence and reference numbers.
- **Staff view:** restricted dashboard with request status workflow (new, in review, quoted, closed).
- **Passport photo preview:** browser-only crop and resolution check; not a government compliance certification or AI-generated image alteration.
- **SEO basics:** metadata, semantic navigation, robots and a dynamic sitemap.
- **Deployment and tests:** Docker, compose, Python test suite, image downloader and provenance docs.

## DALC images

By default venue photos load from public DALC GitHub raw URLs. The source path is original `mansa-s-projects/DALC_OFFICIAL`, with local cropped image fallbacks from the user's screenshots.

To self-host *permitted* original images when you have internet access:

```bash
python scripts/download_dalc_assets.py
# then set TPO_ASSET_MODE=local
```

A full service catalogue is *not* proof of a partner relationship. Verify supplier terms, current prices, date availability and image licensing before promoting bookings.

## API

The authenticated office includes a CSV export of enquiries.


- `GET /api/catalog` supports `?category=&country=&q=&limit=50`.
- `POST /api/enquiries` persists a human-review enquiry and returns a unique reference. It **never** claims a reservation is confirmed.
- `GET /api/health` checks local storage.
- `/office` accesses the private staff dashboard after configuration.

## Test

```bash
pytest -q
```

## Production hard gates

This is a production-structured website but **NOT ready to issue tickets, take deposits, submit visas, or confirm inventory** without paid provider arrangements and legal/operational review. Travelpayouts access, direct hotel booking, private aviation, live passport rules, payments, automated email, multilingual UI and government submissions need independent authorized integrations.

Read `docs/BUILD_SCOPE.md`, `docs/CATALOG_PROVENANCE.md` and `docs/GO_LIVE_CHECKLIST.md` before launching commercially. Please do not advertise the platform as a live-booking service until these gates are met.
