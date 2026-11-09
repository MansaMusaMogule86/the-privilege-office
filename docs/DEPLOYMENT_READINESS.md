# Deployment readiness

**Verdict: not ready for a commercial launch; ready for a private preview.** Nothing has been deployed.

## Ready

* App boots with no secrets; office desk disabled until `TPO_ADMIN_KEY` and `TPO_SESSION_SECRET` are set.
* Dockerfile + compose with persistent volume; `/api/health` reports DB, catalogue, concierge and integration status.
* Security headers (CSP, HSTS when `TPO_SECURE_COOKIES=true`), CSRF, origin checks, rate limits.
* CI: pytest (149), Ruff, crawl, a11y sweep, template report, SEO audit, stress test, Playwright journeys,
  screenshots, Postgres schema job.

## Must be done before public launch

| Item | Owner | Status |
| --- | --- | --- |
| Choose host, region and managed Postgres (D1, D8) | Owner | ⛔ |
| TLS, `TPO_SECURE_COOKIES=true`, `TPO_SITE_URL`, `TPO_TRUST_PROXY=true` behind the proxy | Eng | ⬜ |
| Secrets in a secret manager; rotate admin key | Eng | ⬜ |
| Encrypted backups + a tested restore drill | Eng | ⬜ |
| Error monitoring, uptime checks, log retention | Eng | ⬜ |
| `pip-audit` / dependency scanning in CI | Eng | ⬜ |
| Penetration test | External | ⛔ D9 |
| Legal review: privacy, terms, cookies, cancellations; licences per country | Counsel | ⛔ |
| Media rights for all published photography | Owner | ⛔ |
| Verified contact details (phone, address) set via env | Owner | ⬜ |
| Manual QA on Safari and Firefox, desktop and mobile; screen-reader pass | QA | ⬜ |
| Search Console + CWV field data after go-live | Eng | ⬜ |

## Release procedure (proposed)

1. Tag release; CI green. 2. Deploy to staging with production-like env; run journeys against staging.
3. Owner approval. 4. Deploy; smoke `/api/health`, `/`, `/request`, `/office`. 5. Submit sitemap.
Rollback: redeploy previous tag; database migrations are additive only.
