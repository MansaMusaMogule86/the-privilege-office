# Database schema

| Store | Status | Holds |
| --- | --- | --- |
| SQLite (`data/privilege.sqlite3`) | **Live in the app today** | `enquiries`, `enquiry_notes`, `enquiry_activity` (`app/store.py`) |
| PostgreSQL 16 (`migrations/postgres/`) | **Designed and verified, not applied** — decision D1 | Full marketplace model below |
| JSON registry (`app/registry/*.json`) | **Live** — source of truth for geography and taxonomy | Seeded into Postgres by `scripts/export_registry_sql.py` |

## Verification

`0001_core.sql` and `0002_seed_registry.sql` were applied to a fresh PostgreSQL 16 instance: 30 tables,
177 destinations, 145 categories. `checks/constraints.sql` then proved that an overlapping hold on the same
unit is rejected by the database (`inventory_claims_unit_id_during_excl`) and that a reference listing cannot
be published without a supplier (`listings_check`). CI repeats this on every push (`schema` job).

## Entity map

```
destinations ─┬─< destinations (parent_id, district_id)
              ├─< category_countries >── service_categories >── service_groups
              └─< listings >── suppliers ─< supplier_documents
                     │            └─< memberships >── users
                     ├─ properties (1:1, accommodation)
                     ├─< rate_plans          (EXCLUDE overlapping validity per plan)
                     ├─< inventory_units ─< inventory_claims  (EXCLUDE overlapping time per unit)
                     ├─< listing_media       (rights required)
                     └─< bookings ─< booking_transitions
                                  ├─< payments ── webhook_events (dedupe)
                                  ├─< ledger_entries ── fx_rates
                                  └─ reviews (one per completed booking)
suppliers ─< settlements          affiliate_clicks ─ affiliate_actions
translations (entity, field, locale, status)     audit_log (append-only)     coverage_snapshots
```

## Key design rules

* **Stable IDs.** Destination and category IDs come from the registry and are never reused; slugs can change.
* **Money** is `bigint` minor units with an ISO 4217 code; FX conversions reference an `fx_rates` row so every
  displayed or settled amount is reproducible.
* **Double-booking is impossible at the database layer.** Holds, owner blocks, iCal blocks and bookings all
  live in `inventory_claims` under one `EXCLUDE USING gist (unit_id WITH =, during WITH &&)`. Holds carry
  `expires_at`; a sweeper deletes expired holds; cancellation deletes the claim in the same transaction as the
  state transition.
* **Idempotency.** `bookings.idempotency_key` and `payments.idempotency_key` are unique; a retried request
  returns the existing row. `webhook_events (provider, event_id)` deduplicates provider callbacks.
* **Verification gates in constraints, not just code.** A listing cannot be `verified`/`published` without a
  supplier; `instant` fulfilment requires `published`.
* **Tenant isolation.** Supplier roles require `supplier_id`; every supplier-facing query filters by it
  (enforce with Postgres row-level security when D1 is approved).
* **Audit.** `audit_log` and `booking_transitions` are append-only; grant INSERT/SELECT only.
* **Translations** are rows with `draft → in_review → reviewed`; only `reviewed` values are rendered.
* **No card data** is ever stored; `payments` holds provider references only.

## Indexes

Listed in the migration: `destinations(parent_id)`, partial `listings(destination_id, category_id) WHERE
status='published'`, `bookings(state, created_at)`, `audit_log(entity_type, entity_id, at)`,
`ledger_entries(txn_id)`. Add `pg_trgm` on `listings.title` when search moves to the database.

## Migration path from SQLite

1. Seed registry (0002). 2. Import catalogue entries as `listings.status='reference'`, `supplier_id NULL`,
`legacy_id` = current ID (keeps every URL). 3. Copy enquiries into a Postgres `enquiries` table with the same
columns and the `TPO-` reference. 4. Dual-write enquiries for one release, compare counts, then switch reads.
No existing data is deleted at any step.
