"""Travelpayouts adapter — affiliate data and links only.

What this is: a server-side client for the parts of Travelpayouts that its documentation says any registered
partner can use (checked 2026-11-10, see docs/TRAVELPAYOUTS_INTEGRATION.md):

* Aviasales Data API — cached fares (2–7 days old), ``X-Access-Token`` header.
* Partner links API — converts a brand URL into a tracked affiliate link (100 req/min, 10 links/request).
* Statistics API — reported affiliate actions and earnings, for reconciliation in the office desk.

What this is NOT: a booking engine, merchant of record, payment processor, payout system or source of live
availability. Every result is an *affiliate referral*; the customer books and pays on the brand's site.
Hotellook was closed by Travelpayouts on 2025-10-20, so there is no hotel data API here.

Modes: ``mock`` (default, deterministic fixtures, no network) and ``live`` (requires TRAVELPAYOUTS_API_TOKEN
and TRAVELPAYOUTS_MARKER, plus TRAVELPAYOUTS_MODE=live). Live mode has never been exercised from this
repository: no credentials have been supplied.
"""
from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass

API_HOST = "https://api.travelpayouts.com"
ALLOWED_HOSTS = {"api.travelpayouts.com"}       # SSRF guard: the client never follows other hosts
TIMEOUT_SECONDS = 6.0
RETRIES = 2
CACHE_SECONDS = 3600                             # fares are already days old upstream; an hour is plenty


class TravelpayoutsError(RuntimeError):
    pass


@dataclass(frozen=True)
class Fare:
    origin: str
    destination: str
    depart_date: str
    return_date: str | None
    price: float
    currency: str
    airline: str
    transfers: int
    found_at: str
    link_path: str
    source: str = "aviasales-data-api"

    @property
    def is_cached_reference(self) -> bool:
        return True  # Data API prices are cached search results, never a live quote


class TravelpayoutsClient:
    def __init__(self, token: str = "", marker: str = "", mode: str = "", opener=None, clock=time.monotonic):
        self.token = token or os.environ.get("TRAVELPAYOUTS_API_TOKEN", "")
        self.marker = marker or os.environ.get("TRAVELPAYOUTS_MARKER", "")
        requested = (mode or os.environ.get("TRAVELPAYOUTS_MODE", "mock")).strip().lower()
        self.mode = "live" if requested == "live" and self.token and self.marker else "mock"
        self._opener = opener or urllib.request.urlopen
        self._clock = clock
        self._cache: dict[str, tuple[float, object]] = {}
        self._calls: list[float] = []

    # ------------------------------------------------------------------ status
    def status(self) -> dict:
        return {"provider": "travelpayouts", "mode": self.mode,
                "configured": bool(self.token and self.marker),
                "tested_live": False,
                "role": "affiliate referral only — not merchant of record"}

    # ------------------------------------------------------------------ transport
    def _throttle(self, per_minute: int = 60) -> None:
        now = self._clock()
        self._calls = [stamp for stamp in self._calls if now - stamp < 60]
        if len(self._calls) >= per_minute:
            raise TravelpayoutsError("Local rate limit reached; try again shortly.")
        self._calls.append(now)

    def _request(self, method: str, path: str, params: dict | None = None, body: dict | None = None):
        url = f"{API_HOST}{path}"
        if params:
            url += "?" + urllib.parse.urlencode({k: v for k, v in params.items() if v not in (None, "")})
        parsed = urllib.parse.urlparse(url)
        if parsed.scheme != "https" or parsed.hostname not in ALLOWED_HOSTS:
            raise TravelpayoutsError("Refusing to call a non-Travelpayouts host.")
        cache_key = f"{method} {url} {json.dumps(body, sort_keys=True) if body else ''}"
        cached = self._cache.get(cache_key)
        if cached and self._clock() - cached[0] < CACHE_SECONDS:
            return cached[1]
        self._throttle()
        data = json.dumps(body).encode() if body is not None else None
        request = urllib.request.Request(url, data=data, method=method, headers={  # noqa: S310 -- https + host allowlist above
            "X-Access-Token": self.token, "Accept": "application/json",
            "Accept-Encoding": "identity", "Content-Type": "application/json"})
        last_error: Exception | None = None
        for attempt in range(RETRIES + 1):
            try:
                with self._opener(request, timeout=TIMEOUT_SECONDS) as response:
                    payload = json.loads(response.read().decode("utf-8"))
                self._cache[cache_key] = (self._clock(), payload)
                return payload
            except urllib.error.HTTPError as exc:
                last_error = exc
                if exc.code < 500 and exc.code != 429:
                    break                                # client errors are not retried
            except (urllib.error.URLError, TimeoutError, ValueError) as exc:
                last_error = exc
            time.sleep(min(0.5 * (2 ** attempt), 2.0))
        raise TravelpayoutsError(f"Travelpayouts request failed: {last_error}")

    # ------------------------------------------------------------------ products
    def cheapest_fares(self, origin: str, destination: str, depart: str, return_date: str = "",
                       currency: str = "aed", limit: int = 10) -> list[Fare]:
        """Cheapest cached fares for a route (Aviasales Data API v3 ``prices_for_dates``)."""
        origin, destination = origin.strip().upper()[:3], destination.strip().upper()[:3]
        if self.mode == "mock":
            return _mock_fares(origin, destination, depart, return_date, currency.upper())
        payload = self._request("GET", "/aviasales/v3/prices_for_dates", {
            "origin": origin, "destination": destination, "departure_at": depart,
            "return_at": return_date, "currency": currency.lower(), "sorting": "price",
            "limit": max(1, min(limit, 30)), "one_way": "false" if return_date else "true"})
        if not payload.get("success", False):
            raise TravelpayoutsError(str(payload.get("error") or "Unsuccessful response"))
        fares = []
        for row in payload.get("data", []):
            fares.append(Fare(origin=row.get("origin", origin), destination=row.get("destination", destination),
                              depart_date=row.get("departure_at", ""), return_date=row.get("return_at"),
                              price=float(row.get("price", 0)), currency=payload.get("currency", currency).upper(),
                              airline=row.get("airline", ""), transfers=int(row.get("transfers", 0)),
                              found_at=row.get("found_at", ""), link_path=row.get("link", "")))
        return fares

    def partner_links(self, urls: list[str], project_id: str, sub_id: str = "") -> list[dict]:
        """Convert brand URLs to tracked affiliate links (Partner links API, max 10 per request)."""
        if not urls:
            return []
        urls = urls[:10]
        if self.mode == "mock":
            return [{"url": url, "code": "success",
                     "partner_url": f"https://tp.example.invalid/mock?u={urllib.parse.quote(url)}&sub_id={sub_id}"}
                    for url in urls]
        payload = self._request("POST", "/links/v1/create", body={
            "trs": int(project_id), "marker": int(self.marker), "shorten": True,
            "links": [{"url": url, "sub_id": sub_id} for url in urls]})
        return payload.get("result", {}).get("links", [])

    def actions(self, date_from: str, date_to: str, limit: int = 1000) -> list[dict]:
        """Reported affiliate actions for reconciliation (Statistics API)."""
        if self.mode == "mock":
            return []
        payload = self._request("POST", "/statistics/v1/execute_query", body={
            "fields": ["action_id", "date", "state", "price_eur", "paid_profit_eur", "sub_id"],
            "filters": [{"field": "date", "op": "ge", "value": date_from},
                        {"field": "date", "op": "le", "value": date_to}],
            "limit": max(1, min(limit, 10000))})
        return payload.get("results", payload.get("data", []))


def _mock_fares(origin: str, destination: str, depart: str, return_date: str, currency: str) -> list[Fare]:
    """Deterministic fixtures, clearly labelled. Never shown to customers as real prices."""
    seed = sum(map(ord, origin + destination)) % 400
    return [Fare(origin=origin, destination=destination, depart_date=depart, return_date=return_date or None,
                 price=float(900 + seed + step * 135), currency=currency, airline=airline, transfers=transfers,
                 found_at="mock", link_path="", source="mock")
            for step, (airline, transfers) in enumerate([("XX", 0), ("YY", 1), ("ZZ", 1)])]


def client() -> TravelpayoutsClient:
    return TravelpayoutsClient()
