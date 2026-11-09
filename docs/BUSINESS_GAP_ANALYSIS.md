# Business gap analysis

Ranked by commercial impact. **Evidence** says whether a finding is *verified* (observed in the code, data or
documentation) or a *hypothesis* (needs market data). Effort: S < 1 week, M 1–4 weeks, L > 1 month.

| # | Finding | Impact | Effort | Risk | Evidence |
| --- | --- | --- | --- | --- | --- |
| 1 | **No verified supply.** 285 entries, 0 verified; nothing can be sold as a booking. | Critical | L (business development) | High — reputational if implied otherwise | Verified: `catalog.Item.verified` |
| 2 | **No way to take money.** No gateway, no deposits, no invoices; every quotation is settled outside the site. | Critical | M after D2/D3 | High (regulatory) | Verified |
| 3 | **Revenue leakage on affiliate-able demand.** Flight and hotel intent is captured as free-text enquiries with no affiliate path; Travelpayouts Data API and partner links are available to any registered partner. | High | S (adapter built; needs credentials) | Low | Verified (docs); revenue size is a hypothesis |
| 4 | **Single shared admin key; no roles.** Blocks delegation to staff and suppliers. | High | M | Medium | Verified |
| 5 | **No transactional email.** Clients get a reference on screen only; no confirmation, no follow-up, no waitlist announcement. Weakest conversion point after submission. | High | S once a provider is approved | Low | Verified |
| 6 | **Thin destination content outside Dubai.** 4 of 141 destination pages are indexable. Organic acquisition for Morocco and Sri Lanka depends on reviewed guides. | High | M (writing + review) | Low | Verified (SEO audit); demand per city is a hypothesis |
| 7 | **Abu Dhabi and the northern emirates have zero entries.** The UAE is live as a market, but supply is Dubai-only. | High | M | Medium | Verified (coverage matrix) |
| 8 | **No trust signals beyond copy.** No reviews (correctly — none exist), no supplier licence display, no named team, no verified office address/NAP. | Medium | S–M | Medium | Verified |
| 9 | **Out-of-market hotel references** (Paris, London, Venice, Tokyo, Hong Kong, Singapore, Maldives) blur positioning next to coming-soon previews. | Medium | S (decision D6) | Low | Verified |
| 10 | **Conversion friction:** enquiry forms ask for message text first; no saved trips or account to return to. | Medium | M | Low | Hypothesis — measure with analytics after consent banner |
| 11 | **No analytics or Search Console** — demand, funnels and SEO impact are unmeasured. | Medium | S (Search Console token env var is ready; analytics needs consent) | Low | Verified |
| 12 | **Concierge depends on manual polling** of `/office`; no SLA alerts. | Medium | S | Medium | Verified |
| 13 | **Membership** has no pricing or benefits — interest is captured but not monetised. | Low–Medium | M | Medium | Verified; willingness to pay is a hypothesis |
| 14 | **High-demand coming-soon markets** (e.g. Mykonos, Ibiza, Maldives) may draw GCC demand earlier than supply exists. | Opportunity | S (waitlist live) | Low | Hypothesis — waitlist counts per destination will test it |

## Monetisation options (to validate)

Commission on supplier bookings (agent model) · affiliate commission on flights/hotels/activities · concierge
service fee on complex itineraries · membership retainer · corporate accounts. None is implemented; each needs the
payment and contract decisions in `IMPLEMENTATION_ROADMAP.md`.

## Operational bottlenecks

Manual supplier outreach per request; no supplier SLA tracking; no quotation template; email-only follow-up.
The schema (`suppliers`, `bookings`, `booking_transitions`) is designed to remove these once Phase 4–6 are approved.
