# Production launch checklist

1. Verify each supplier, operating license, contract, booking terms and data processing requirements.
2. Secure usage rights for all imported restaurant, club, hotel and supplier photos; self-host approved assets.
3. Verify brand ownership, domain and email. Provide working verified customer support contact details.
4. Configure `TPO_ADMIN_KEY` and `TPO_SESSION_SECRET` with long random values; enable secure cookies with TLS.
5. Move enquiries to managed PostgreSQL for multi-instance cloud hosting or deploy on one persistent secured VPS with monitored SQLite volume and encrypted backups.
6. Configure an operator workflow that checks /office and follows up on each enquiry. Add real email alerts only after verifying SMTP integration.
7. Complete official Privacy Policy, Terms, cancellation/refund policy and cross-border privacy assessment with qualified advisers.
8. Complete SEO content review, country-specific landing pages, language translations and structured data validation.
9. Approve and implement Travelpayouts hotel/flight products only to the extent your account and agreements authorize.
10. Integrate tested operator APIs, quote workflows, payment intents, idempotent webhooks and reconciliation before enabling instant reservations.
11. Visa rules must come from licensed/current sources with human verification; do not treat the static reference eligibility values as factual.
12. Conduct browser QA on real Chrome/Safari/Firefox, both desktop/mobile. Automated Chromium journeys
    (38, plus a 30-route console-error screenshot pass and a 31-route accessibility sweep) already pass on
    every build; Safari and Firefox remain to be checked by hand.
13. Set up error monitoring, backup restoration drills, penetration testing, rate limiting across instances and incident response.
