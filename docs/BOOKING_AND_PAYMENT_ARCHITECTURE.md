# Booking and payment architecture

**Status: designed, not implemented.** Today the site takes enquiries only and collects no payment. The
schema in `migrations/postgres/0001_core.sql` implements the storage side of this design and is verified on
PostgreSQL 16. Wiring it into the app is blocked on D1 (Postgres), D2 (gateway) and D3 (merchant of record).

## Five workflows, kept separate

| Workflow (`fulfilment_mode`) | Who confirms | Money flow | When allowed |
| --- | --- | --- | --- |
| `quote` — concierge | Office, after supplier writes back | Per written quotation | Always (current behaviour) |
| `manual_confirmation` | Supplier, in writing, within an SLA | Charge after confirmation | Verified supplier |
| `request_to_book` | Supplier accepts in dashboard within N hours; hold placed meanwhile | Authorise on request, capture on accept, void on decline/timeout | Verified supplier + calendar |
| `instant` | System, against a live calendar | Capture at checkout | Verified supplier + synced calendar + published listing (DB-enforced) |
| `affiliate` | Third-party brand | None through us; commission reported by the network | Travelpayouts programs joined |

## Booking state machine

```
draft ─► pending ─► held ─► awaiting_payment ─► confirmed ─► fulfilled
   │        │         │            │                │
   │        │         └─(expiry)──►│                ├─► cancelled ─► refund_pending ─► refunded
   └────────┴──────────► failed ◄──┘                └─► disputed
```

* Every transition is a row in `booking_transitions` (from, to, actor, reason) written in the same transaction.
* `held` inserts an `inventory_claims` row (`kind='hold'`, `expires_at = now() + 15 min`); the exclusion
  constraint makes a competing hold fail atomically. `confirmed` converts the hold to `kind='booking'`.
* A background sweeper releases expired holds and moves the booking to `failed` with reason `hold_expired`.
* `create_booking` is idempotent on a client-generated key; a retry returns the same booking.

## Payments

* Hosted payment page or tokenised fields from the chosen gateway only — **no card number ever reaches our
  servers** (keeps PCI scope at SAQ-A).
* Payment intents keyed by `idempotency_key`; webhooks verified by signature, stored in `webhook_events`
  (provider, event_id) for deduplication and replay protection, processed exactly once.
* Ledger: every money movement is a balanced double-entry transaction in `ledger_entries` (accounts:
  `guest_receivable`, `cash_clearing`, `supplier_payable`, `commission_revenue`, `refunds_payable`, `vat_output`).
* Settlements batch `supplier_payable` per supplier and period; approval by a `finance` role; payout by bank
  transfer or gateway payouts where supported.
* Reconciliation job compares gateway settlement reports to ledger daily; mismatches open an office task.

## Currencies and FX

* Settlement currencies: **AED** (UAE), **MAD** (Morocco), **LKR** (Sri Lanka) — the supplier's currency.
* Display currencies (USD, EUR, GBP…) are *informational*, converted with a dated `fx_rates` row and labelled
  "approximate"; the charge happens in the settlement currency unless the gateway supports a quoted
  multi-currency price, in which case the rate locked at checkout is stored with the booking.
* FX source to be chosen (central bank reference rates or gateway rates); store source and timestamp.
* Moroccan dirham and Sri Lankan rupee have currency-control rules for cross-border collection and payout —
  **flagged for local legal and banking review** before enabling MAD/LKR charging.

## Cancellations and refunds

* `cancellation_policies.rules` is a list of `{before_hours, refund_pct}` tiers copied onto the booking at
  confirmation (later policy edits never change an existing booking).
* Refunds go back to the original payment method via the gateway; partial refunds supported; ledger records
  the reversal; booking moves `refund_pending → refunded` on the gateway webhook.

## Commission accounting

Agent model (recommended start, D3): supplier is merchant of record, we invoice commission
(`commission_bps` per supplier contract). Merchant model (later): we collect full amount, recognise commission
as revenue and the remainder as `supplier_payable`; VAT and invoicing obligations change — needs tax advice.

## Gateway selection (D2) — criteria, not a choice

A gateway is chosen only after written confirmation of: our entity's eligibility in its jurisdiction, cards and
local methods supported per market, settlement currency and bank country, payout to third-party suppliers
(marketplace / split payments), chargeback handling, 3-D Secure, fees, and webhook signing. Candidates to
query: Stripe (availability for UAE entities), Network International, Telr, Checkout.com (UAE); CMI and
local banks (Morocco); local acquirers (Sri Lanka). **Nothing has been signed or configured.**
