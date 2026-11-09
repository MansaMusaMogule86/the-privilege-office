"""Travelpayouts adapter: mock by default, live only with credentials, host-locked, cached, retried."""
from __future__ import annotations

import io
import json
import sys
import urllib.error
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.integrations import travelpayouts as tp  # noqa: E402


class FakeResponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def test_defaults_to_mock_without_credentials(monkeypatch):
    monkeypatch.delenv("TRAVELPAYOUTS_API_TOKEN", raising=False)
    client = tp.TravelpayoutsClient(mode="live")
    assert client.mode == "mock"
    fares = client.cheapest_fares("dxb", "cmb", "2026-12")
    assert fares and all(f.source == "mock" for f in fares)
    assert client.status()["tested_live"] is False


def test_live_mode_parses_data_api_and_caches():
    calls = []

    def opener(request, timeout):
        calls.append((request.full_url, request.headers))
        assert timeout == tp.TIMEOUT_SECONDS
        body = {"success": True, "currency": "aed", "data": [
            {"origin": "DXB", "destination": "CMB", "departure_at": "2026-12-04T02:10:00+04:00", "price": 1240,
             "airline": "UL", "transfers": 0, "found_at": "2026-11-08T10:00:00Z", "link": "/search/x"}]}
        return FakeResponse(json.dumps(body).encode())

    client = tp.TravelpayoutsClient(token="t", marker="123", mode="live", opener=opener)
    first = client.cheapest_fares("DXB", "CMB", "2026-12")
    second = client.cheapest_fares("DXB", "CMB", "2026-12")
    assert first == second and len(calls) == 1          # cached
    assert first[0].price == 1240 and first[0].currency == "AED" and first[0].is_cached_reference
    assert calls[0][1]["X-access-token"] == "t"
    assert calls[0][0].startswith("https://api.travelpayouts.com/aviasales/v3/prices_for_dates?")


def test_client_errors_are_not_retried(monkeypatch):
    monkeypatch.setattr(tp.time, "sleep", lambda s: None)
    attempts = []

    def opener(request, timeout):
        attempts.append(1)
        raise urllib.error.HTTPError(request.full_url, 401, "Unauthorized", {}, None)

    client = tp.TravelpayoutsClient(token="t", marker="1", mode="live", opener=opener)
    with pytest.raises(tp.TravelpayoutsError):
        client.cheapest_fares("DXB", "RAK", "2026-12")
    assert len(attempts) == 1


def test_server_errors_are_retried_then_fail(monkeypatch):
    monkeypatch.setattr(tp.time, "sleep", lambda s: None)
    attempts = []

    def opener(request, timeout):
        attempts.append(1)
        raise urllib.error.HTTPError(request.full_url, 503, "Unavailable", {}, None)

    client = tp.TravelpayoutsClient(token="t", marker="1", mode="live", opener=opener)
    with pytest.raises(tp.TravelpayoutsError):
        client.cheapest_fares("DXB", "RAK", "2026-12")
    assert len(attempts) == tp.RETRIES + 1


def test_partner_links_capped_at_ten_and_mocked():
    client = tp.TravelpayoutsClient(mode="mock")
    links = client.partner_links([f"https://example.com/{i}" for i in range(15)], project_id="1", sub_id="dest-ae")
    assert len(links) == 10 and all("sub_id=dest-ae" in link["partner_url"] for link in links)


def test_refuses_foreign_hosts(monkeypatch):
    client = tp.TravelpayoutsClient(token="t", marker="1", mode="live", opener=lambda *a, **k: None)
    monkeypatch.setattr(tp, "API_HOST", "http://169.254.169.254")
    with pytest.raises(tp.TravelpayoutsError, match="non-Travelpayouts host"):
        client.cheapest_fares("DXB", "CMB", "2026-12")
