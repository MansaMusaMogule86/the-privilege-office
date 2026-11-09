-- The Privilege Office — core marketplace schema (PostgreSQL 15+).
--
-- STATUS: designed, NOT applied. The running application still uses SQLite for enquiries only.
-- Applying this migration to any shared or production database requires explicit owner approval
-- (see docs/IMPLEMENTATION_ROADMAP.md, decision D1).
--
-- Conventions: UUID primary keys, timestamptz everywhere, money as integer minor units + ISO 4217
-- currency, soft state via explicit status enums, append-only audit and ledger tables.

BEGIN;

CREATE EXTENSION IF NOT EXISTS pgcrypto;   -- gen_random_uuid()
CREATE EXTENSION IF NOT EXISTS btree_gist; -- exclusion constraints on date ranges
CREATE EXTENSION IF NOT EXISTS citext;     -- case-insensitive email

-- ---------------------------------------------------------------------------
-- Geography and taxonomy (seeded from app/registry/*.json)
-- ---------------------------------------------------------------------------
CREATE TYPE destination_type AS ENUM ('country', 'region', 'district', 'city', 'area', 'zone', 'venue_point');

CREATE TABLE destinations (
    id              text PRIMARY KEY,                 -- stable registry id, e.g. 'ae-dubai'
    type            destination_type NOT NULL,
    parent_id       text REFERENCES destinations(id),
    district_id     text REFERENCES destinations(id),
    slug            text NOT NULL,
    name            text NOT NULL,
    iso_3166        text,
    currency        char(3),
    latitude        numeric(9, 6),
    longitude       numeric(9, 6),
    geo_source      text,                              -- required when coordinates are set
    restricted      boolean NOT NULL DEFAULT false,
    restriction_note text,
    content_status  text NOT NULL DEFAULT 'none' CHECK (content_status IN ('none', 'draft', 'reviewed')),
    status          text CHECK (status IN ('live', 'coming_soon', 'planned')),   -- NULL = inherit from parent
    continent       text,
    summary         text,                              -- factual preview copy (coming-soon pages)
    seo_title       text CHECK (char_length(seo_title) <= 70),
    seo_description text CHECK (char_length(seo_description) <= 170),
    intro           text,
    hero_media_id   uuid,                              -- listing_media-style asset with recorded rights
    registry_version text NOT NULL,
    created_at      timestamptz NOT NULL DEFAULT now(),
    updated_at      timestamptz NOT NULL DEFAULT now(),
    UNIQUE (parent_id, slug),
    CHECK ((latitude IS NULL) = (geo_source IS NULL))
);
CREATE INDEX destinations_parent_idx ON destinations (parent_id);

CREATE TABLE service_groups (
    id          text PRIMARY KEY,                     -- 'desert'
    name        text NOT NULL,
    sort_order  int NOT NULL DEFAULT 0,
    taxonomy_version text NOT NULL
);

CREATE TABLE service_categories (
    id          text PRIMARY KEY,                     -- 'desert.safari' (never reused)
    group_id    text NOT NULL REFERENCES service_groups(id),
    name        text NOT NULL,
    aliases     text[] NOT NULL DEFAULT '{}',
    flags       jsonb NOT NULL DEFAULT '{}',          -- licensed_operator, safety_sensitive, ...
    availability text NOT NULL DEFAULT 'standard' CHECK (availability IN ('standard', 'conditional')),
    retired_at  timestamptz
);

CREATE TABLE category_countries (
    category_id text REFERENCES service_categories(id),
    country_id  text REFERENCES destinations(id),
    PRIMARY KEY (category_id, country_id)
);

CREATE TABLE translations (
    entity_type text NOT NULL,                        -- 'destination', 'category', 'listing', 'page'
    entity_id   text NOT NULL,
    field       text NOT NULL,
    locale      text NOT NULL,                        -- BCP 47: 'ar', 'fr', 'si', 'ta'
    value       text NOT NULL,
    status      text NOT NULL DEFAULT 'draft' CHECK (status IN ('draft', 'in_review', 'reviewed')),
    reviewed_by uuid,
    reviewed_at timestamptz,
    PRIMARY KEY (entity_type, entity_id, field, locale)
);

CREATE TABLE waitlist (
    id             bigserial PRIMARY KEY,
    destination_id text NOT NULL REFERENCES destinations(id),
    email          citext NOT NULL,
    name           text,
    interests      text[] NOT NULL DEFAULT '{}',
    consented_at   timestamptz NOT NULL DEFAULT now(),
    notified_at    timestamptz,
    UNIQUE (destination_id, email)
);

-- Coverage is derived, but snapshotting it gives the admin matrix a history.
CREATE TABLE coverage_snapshots (
    destination_id text REFERENCES destinations(id),
    group_id       text REFERENCES service_groups(id),
    state          text NOT NULL CHECK (state IN ('restricted', 'unavailable', 'unresearched', 'researched',
                                                  'supplier_pending', 'verified', 'live')),
    listing_count  int NOT NULL DEFAULT 0,
    taken_at       timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (destination_id, group_id, taken_at)
);

-- ---------------------------------------------------------------------------
-- Identity, roles and audit
-- ---------------------------------------------------------------------------
CREATE TABLE users (
    id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    email         citext UNIQUE NOT NULL,
    display_name  text,
    phone         text,
    password_hash text,                               -- argon2id; NULL for passwordless / SSO
    mfa_enabled   boolean NOT NULL DEFAULT false,
    locale        text NOT NULL DEFAULT 'en',
    created_at    timestamptz NOT NULL DEFAULT now(),
    disabled_at   timestamptz
);

CREATE TYPE role_name AS ENUM ('guest', 'supplier_member', 'supplier_admin', 'concierge', 'finance', 'admin');

CREATE TABLE suppliers (
    id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    legal_name       text NOT NULL,
    trade_name       text,
    country_id       text NOT NULL REFERENCES destinations(id),
    status           text NOT NULL DEFAULT 'prospect'
                     CHECK (status IN ('prospect', 'documents_pending', 'under_review', 'verified', 'suspended', 'offboarded')),
    trade_licence_no text,
    licence_expires  date,
    insurance_expires date,
    commission_bps   int CHECK (commission_bps BETWEEN 0 AND 10000),
    payout_currency  char(3),
    verified_by      uuid REFERENCES users(id),
    verified_at      timestamptz,
    created_at       timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE memberships (                           -- RBAC; supplier-scoped roles isolate tenants
    user_id     uuid REFERENCES users(id),
    role        role_name NOT NULL,
    supplier_id uuid REFERENCES suppliers(id),
    granted_at  timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (user_id, role, supplier_id),
    CHECK ((role IN ('supplier_member', 'supplier_admin')) = (supplier_id IS NOT NULL))
);

CREATE TABLE supplier_documents (
    id           uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    supplier_id  uuid NOT NULL REFERENCES suppliers(id),
    kind         text NOT NULL,                      -- trade_licence, insurance, holiday_home_permit, ...
    storage_key  text NOT NULL,                      -- object storage key; never a public URL
    sha256       char(64) NOT NULL,
    expires_on   date,
    review_state text NOT NULL DEFAULT 'pending' CHECK (review_state IN ('pending', 'accepted', 'rejected')),
    reviewed_by  uuid REFERENCES users(id),
    uploaded_at  timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE audit_log (                             -- append-only; no UPDATE/DELETE grants
    id          bigserial PRIMARY KEY,
    at          timestamptz NOT NULL DEFAULT now(),
    actor_id    uuid,
    actor_role  text,
    action      text NOT NULL,
    entity_type text NOT NULL,
    entity_id   text NOT NULL,
    before      jsonb,
    after       jsonb,
    ip          inet,
    request_id  text
);
CREATE INDEX audit_entity_idx ON audit_log (entity_type, entity_id, at DESC);

-- ---------------------------------------------------------------------------
-- Listings (activities, vehicles, charters, accommodation)
-- ---------------------------------------------------------------------------
CREATE TYPE listing_kind AS ENUM ('activity', 'accommodation', 'vehicle', 'charter', 'transfer', 'venue', 'service');
CREATE TYPE fulfilment_mode AS ENUM ('instant', 'request_to_book', 'quote', 'affiliate', 'manual_confirmation');

CREATE TABLE listings (
    id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    legacy_id       text UNIQUE,                     -- catalogue id, e.g. 'restaurants-nobu'
    supplier_id     uuid REFERENCES suppliers(id),   -- NULL only for unverified reference entries
    kind            listing_kind NOT NULL,
    category_id     text NOT NULL REFERENCES service_categories(id),
    destination_id  text NOT NULL REFERENCES destinations(id),
    title           text NOT NULL,
    summary         text,
    status          text NOT NULL DEFAULT 'reference'
                    CHECK (status IN ('reference', 'draft', 'in_review', 'verified', 'published', 'paused', 'retired')),
    fulfilment      fulfilment_mode NOT NULL DEFAULT 'quote',
    min_age         int,
    accessibility   jsonb NOT NULL DEFAULT '{}',
    audience        text[] NOT NULL DEFAULT '{}',    -- family, accessible, senior, pet, child
    meeting_point   jsonb,
    cancellation_policy_id uuid,
    content_status  text NOT NULL DEFAULT 'none' CHECK (content_status IN ('none', 'draft', 'reviewed')),
    created_at      timestamptz NOT NULL DEFAULT now(),
    updated_at      timestamptz NOT NULL DEFAULT now(),
    -- Only a verified supplier's listing can ever be bookable.
    CHECK (status NOT IN ('verified', 'published') OR supplier_id IS NOT NULL),
    CHECK (fulfilment <> 'instant' OR status = 'published')
);
CREATE INDEX listings_destination_idx ON listings (destination_id, category_id) WHERE status = 'published';

CREATE TABLE listing_media (
    id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    listing_id  uuid NOT NULL REFERENCES listings(id) ON DELETE CASCADE,
    storage_key text NOT NULL,
    kind        text NOT NULL CHECK (kind IN ('image', 'video')),
    alt_text    text,
    width       int, height int,
    rights      text NOT NULL CHECK (rights IN ('owned', 'licensed', 'supplier_granted', 'unverified')),
    rights_evidence text,
    sort_order  int NOT NULL DEFAULT 0
);

CREATE TABLE properties (                            -- accommodation detail, 1:1 with a listing
    listing_id        uuid PRIMARY KEY REFERENCES listings(id) ON DELETE CASCADE,
    property_type     text NOT NULL CHECK (property_type IN ('entire_home', 'apartment', 'villa', 'private_room',
                                                            'riad', 'serviced_apartment', 'hotel', 'resort')),
    bedrooms          int, bathrooms numeric(3, 1), max_guests int NOT NULL,
    amenities         text[] NOT NULL DEFAULT '{}',
    house_rules       jsonb NOT NULL DEFAULT '{}',
    check_in_from     time, check_out_by time,
    min_nights        int NOT NULL DEFAULT 1,
    registration_no   text,                          -- e.g. Dubai holiday-home permit; required before publish
    registration_authority text,
    registration_expires date,
    ical_import_url   text,                          -- fetched through the SSRF-guarded fetcher only
    ical_export_token text UNIQUE
);

CREATE TABLE rate_plans (
    id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    listing_id    uuid NOT NULL REFERENCES listings(id) ON DELETE CASCADE,
    name          text NOT NULL,
    currency      char(3) NOT NULL,
    valid_during  daterange NOT NULL,
    base_amount   bigint NOT NULL CHECK (base_amount >= 0),   -- minor units per night / per unit
    unit          text NOT NULL CHECK (unit IN ('night', 'person', 'hour', 'day', 'booking')),
    cleaning_fee  bigint NOT NULL DEFAULT 0,
    deposit_amount bigint NOT NULL DEFAULT 0,
    tax_rules     jsonb NOT NULL DEFAULT '[]',                 -- jurisdiction-specific, reviewed
    EXCLUDE USING gist (listing_id WITH =, name WITH =, valid_during WITH &&)
);

CREATE TABLE inventory_units (                       -- one row per bookable unit (room, car, boat slot)
    id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    listing_id  uuid NOT NULL REFERENCES listings(id) ON DELETE CASCADE,
    label       text NOT NULL,
    capacity    int NOT NULL DEFAULT 1
);

-- Holds, blocks and confirmed stays share one table so the exclusion constraint makes double
-- booking impossible at the database level, whatever the application does.
CREATE TABLE inventory_claims (
    id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    unit_id     uuid NOT NULL REFERENCES inventory_units(id),
    during      tstzrange NOT NULL,
    kind        text NOT NULL CHECK (kind IN ('hold', 'booking', 'owner_block', 'ical_block')),
    booking_id  uuid,
    expires_at  timestamptz,                         -- holds only; a sweeper releases expired holds
    created_at  timestamptz NOT NULL DEFAULT now(),
    CHECK ((kind = 'hold') = (expires_at IS NOT NULL)),
    EXCLUDE USING gist (unit_id WITH =, during WITH &&)
);

CREATE TABLE calendar_sync (
    listing_id    uuid PRIMARY KEY REFERENCES listings(id) ON DELETE CASCADE,
    last_fetch_at timestamptz,
    last_status   text,
    last_error    text,
    events_seen   int
);

-- ---------------------------------------------------------------------------
-- Bookings, payments, ledger
-- ---------------------------------------------------------------------------
CREATE TYPE booking_state AS ENUM ('draft', 'pending', 'held', 'awaiting_payment', 'confirmed', 'fulfilled',
                                   'cancelled', 'refund_pending', 'refunded', 'failed', 'disputed');

CREATE TABLE bookings (
    id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    reference        text UNIQUE NOT NULL,           -- TPO-XXXXXXXX, shared with enquiries
    enquiry_ref      text,                           -- link to the legacy enquiry if it started there
    guest_id         uuid REFERENCES users(id),
    listing_id       uuid REFERENCES listings(id),
    supplier_id      uuid REFERENCES suppliers(id),
    fulfilment       fulfilment_mode NOT NULL,
    state            booking_state NOT NULL DEFAULT 'draft',
    party            jsonb NOT NULL DEFAULT '{}',
    starts_at        timestamptz, ends_at timestamptz,
    currency         char(3) NOT NULL,
    total_amount     bigint NOT NULL DEFAULT 0,
    commission_amount bigint NOT NULL DEFAULT 0,
    idempotency_key  text UNIQUE NOT NULL,           -- client-supplied; replays return the same booking
    affiliate_click_id text,                         -- affiliate referrals are tracked, never settled here
    created_at       timestamptz NOT NULL DEFAULT now(),
    updated_at       timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX bookings_state_idx ON bookings (state, created_at DESC);

CREATE TABLE booking_transitions (                   -- every state change, who and why
    id          bigserial PRIMARY KEY,
    booking_id  uuid NOT NULL REFERENCES bookings(id),
    from_state  booking_state, to_state booking_state NOT NULL,
    actor_id    uuid, reason text,
    at          timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE payments (                              -- provider references only; never card data
    id                 uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    booking_id         uuid NOT NULL REFERENCES bookings(id),
    provider           text NOT NULL,
    provider_intent_id text NOT NULL,
    state              text NOT NULL CHECK (state IN ('created', 'requires_action', 'authorised', 'captured',
                                                      'failed', 'refunded', 'partially_refunded', 'disputed')),
    amount             bigint NOT NULL, currency char(3) NOT NULL,
    idempotency_key    text UNIQUE NOT NULL,
    created_at         timestamptz NOT NULL DEFAULT now(),
    UNIQUE (provider, provider_intent_id)
);

CREATE TABLE webhook_events (                        -- dedupe + replay protection
    provider     text NOT NULL,
    event_id     text NOT NULL,
    received_at  timestamptz NOT NULL DEFAULT now(),
    signature_ok boolean NOT NULL,
    payload      jsonb NOT NULL,
    processed_at timestamptz,
    PRIMARY KEY (provider, event_id)
);

CREATE TABLE ledger_entries (                        -- double-entry; sum(amount) per txn_id = 0
    id        bigserial PRIMARY KEY,
    txn_id    uuid NOT NULL,
    booking_id uuid REFERENCES bookings(id),
    account   text NOT NULL,                         -- guest_receivable, supplier_payable, commission_revenue, ...
    amount    bigint NOT NULL,                       -- signed minor units
    currency  char(3) NOT NULL,
    fx_rate_id bigint,
    at        timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ledger_txn_idx ON ledger_entries (txn_id);

CREATE TABLE fx_rates (
    id         bigserial PRIMARY KEY,
    base       char(3) NOT NULL, quote char(3) NOT NULL,
    rate       numeric(18, 8) NOT NULL,
    source     text NOT NULL,
    as_of      timestamptz NOT NULL,
    UNIQUE (base, quote, as_of)
);

CREATE TABLE settlements (
    id           uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    supplier_id  uuid NOT NULL REFERENCES suppliers(id),
    period       daterange NOT NULL,
    currency     char(3) NOT NULL,
    gross_amount bigint NOT NULL, commission_amount bigint NOT NULL, net_amount bigint NOT NULL,
    state        text NOT NULL CHECK (state IN ('draft', 'approved', 'paid', 'failed')),
    approved_by  uuid REFERENCES users(id),
    paid_at      timestamptz
);

CREATE TABLE cancellation_policies (
    id    uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    name  text NOT NULL,
    rules jsonb NOT NULL                              -- [{"before_hours": 72, "refund_pct": 100}, ...]
);

CREATE TABLE reviews (                               -- only from completed, verified bookings
    id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    booking_id  uuid UNIQUE NOT NULL REFERENCES bookings(id),
    rating      smallint NOT NULL CHECK (rating BETWEEN 1 AND 5),
    body        text,
    state       text NOT NULL DEFAULT 'pending' CHECK (state IN ('pending', 'published', 'rejected')),
    created_at  timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE wishlists (
    user_id    uuid REFERENCES users(id) ON DELETE CASCADE,
    listing_id uuid REFERENCES listings(id) ON DELETE CASCADE,
    added_at   timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (user_id, listing_id)
);

-- Affiliate attribution (Travelpayouts and similar). Earnings are reported by the network, not booked here.
CREATE TABLE affiliate_clicks (
    id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    network     text NOT NULL,
    program     text NOT NULL,
    sub_id      text NOT NULL UNIQUE,
    destination_id text REFERENCES destinations(id),
    page_path   text,
    created_at  timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE affiliate_actions (
    network     text NOT NULL,
    action_id   text NOT NULL,
    sub_id      text,
    state       text NOT NULL,                       -- as reported: processing / paid / canceled
    price_minor bigint, profit_minor bigint, currency char(3),
    reported_at timestamptz NOT NULL,
    PRIMARY KEY (network, action_id)
);

COMMIT;
