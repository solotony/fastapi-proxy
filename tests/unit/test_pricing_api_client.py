"""Tests for Pricing API HTTP client."""

from datetime import date

import httpx
import pytest

from app.clients.exceptions import ExternalApiError
from app.clients.pricing_api import PricingApiClient, reset_semaphore


@pytest.fixture(autouse=True)
def _reset_semaphore() -> None:
    reset_semaphore()


@pytest.mark.asyncio
async def test_fetch_hotel_prices_success() -> None:
    payload = {
        "101_standard": [
            {
                "date_from": "2026-07-01",
                "date_to": "2026-07-07",
                "whole": 100,
                "place": 70,
                "extra": 20,
                "child": 50,
            }
        ]
    }

    async def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/pricing/hotel-1/"
        return httpx.Response(200, json=payload)

    transport = httpx.MockTransport(handler)
    client = PricingApiClient(
        client=httpx.AsyncClient(transport=transport, base_url="http://test"),
    )

    data, retry_count, duration = await client.fetch_hotel_prices("hotel-1")
    assert retry_count == 0
    assert duration >= 0
    assert "101_standard" in data
    assert data["101_standard"][0].date_from == date(2026, 7, 1)
    await client.close()


@pytest.mark.asyncio
async def test_fetch_hotel_prices_retries_on_503() -> None:
    attempts = 0

    async def handler(_request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        if attempts < 3:
            return httpx.Response(503, json={"detail": "unavailable"})
        return httpx.Response(
            200,
            json={
                "101_standard": [
                    {
                        "date_from": "2026-07-01",
                        "date_to": "2026-07-07",
                        "whole": 100,
                        "place": 70,
                        "extra": 20,
                        "child": 50,
                    }
                ]
            },
        )

    transport = httpx.MockTransport(handler)
    client = PricingApiClient(
        client=httpx.AsyncClient(transport=transport, base_url="http://test"),
    )

    data, retry_count, _duration = await client.fetch_hotel_prices("hotel-1")
    assert attempts == 3
    assert retry_count == 2
    assert "101_standard" in data
    await client.close()


@pytest.mark.asyncio
async def test_fetch_hotel_prices_raises_after_retries() -> None:
    async def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, json={"detail": "error"})

    transport = httpx.MockTransport(handler)
    client = PricingApiClient(
        client=httpx.AsyncClient(transport=transport, base_url="http://test"),
    )

    with pytest.raises(ExternalApiError) as exc_info:
        await client.fetch_hotel_prices("hotel-1")
    assert exc_info.value.retry_count == 2
    await client.close()
