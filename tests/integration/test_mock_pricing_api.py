"""Tests for mock pricing API."""

import pytest
from httpx import ASGITransport, AsyncClient

from pricing_api.main import app


@pytest.mark.asyncio
async def test_mock_pricing_api_returns_data(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MOCK_MIN_DELAY_SECONDS", "0")
    monkeypatch.setenv("MOCK_MAX_DELAY_SECONDS", "0")
    monkeypatch.setenv("MOCK_ERROR_RATE", "0")
    monkeypatch.setenv("MOCK_TIMEOUT_RATE", "0")

    # Reload module settings after env change
    import importlib

    import pricing_api.main as pricing_main

    importlib.reload(pricing_main)

    transport = ASGITransport(app=pricing_main.app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/pricing/hotel-test/")
    assert response.status_code == 200
    data = response.json()
    assert "101_standard" in data
    assert isinstance(data["101_standard"], list)
    assert "date_from" in data["101_standard"][0]
