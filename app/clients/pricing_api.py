"""HTTP client for the external Pricing API."""

import asyncio
import time
from typing import Any

import httpx

from app.clients.exceptions import ExternalApiError
from app.core.config import settings
from app.core.logging import get_logger
from app.core.metrics import ACTIVE_EXTERNAL_REQUESTS, EXTERNAL_API_DURATION_SECONDS
from app.schemas.pricing import HotelPricingResponse, PricePeriod
from app.utils.retry import RetryExhaustedError, retry_async

logger = get_logger(__name__)

_semaphore: asyncio.Semaphore | None = None


def _get_semaphore() -> asyncio.Semaphore:
    """Return process-wide semaphore limiting concurrent external requests."""
    global _semaphore
    if _semaphore is None:
        _semaphore = asyncio.Semaphore(settings.external_api_max_concurrent)
    return _semaphore


def reset_semaphore() -> None:
    """Reset the global semaphore — for tests only."""
    global _semaphore
    _semaphore = None


def _is_retryable(exc: Exception) -> bool:
    """Determine whether an exception warrants a retry."""
    if isinstance(exc, httpx.TimeoutException | httpx.ConnectError | httpx.NetworkError):
        return True
    if isinstance(exc, httpx.HTTPStatusError):
        return exc.response.status_code >= 500
    return False


def _parse_response(payload: dict[str, Any]) -> HotelPricingResponse:
    """Validate and parse raw JSON into typed pricing response."""
    result: HotelPricingResponse = {}
    for key, periods in payload.items():
        result[key] = [PricePeriod.model_validate(period) for period in periods]
    return result


class PricingApiClient:
    """Async HTTP client for fetching hotel pricing data."""

    def __init__(
        self,
        base_url: str | None = None,
        timeout_seconds: int | None = None,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self._base_url = (base_url or settings.pricing_api_url).rstrip("/")
        self._timeout = timeout_seconds or settings.external_api_timeout_seconds
        self._client = client or httpx.AsyncClient(
            base_url=self._base_url,
            timeout=httpx.Timeout(self._timeout),
        )
        self._owns_client = client is None

    async def close(self) -> None:
        """Close the underlying HTTP client if owned by this instance."""
        if self._owns_client:
            await self._client.aclose()

    async def fetch_hotel_prices(self, hotel_id: str) -> tuple[HotelPricingResponse, int, float]:
        """Fetch all pricing data for a hotel.

        Returns:
            Tuple of (pricing data, retry count, external API duration in seconds).
        """
        semaphore = _get_semaphore()

        async def _do_request() -> HotelPricingResponse:
            response = await self._client.get(f"/pricing/{hotel_id}/")
            response.raise_for_status()
            data = response.json()
            if not isinstance(data, dict):
                msg = "Invalid pricing API response: expected object"
                raise ExternalApiError(msg)
            return _parse_response(data)

        async with semaphore:
            ACTIVE_EXTERNAL_REQUESTS.inc()
            start = time.perf_counter()
            retry_count = 0
            try:
                try:
                    result, retry_count = await retry_async(
                        _do_request,
                        max_attempts=settings.retry_max_attempts,
                        backoff_seconds=settings.retry_backoff_list,
                        is_retryable=_is_retryable,
                    )
                except RetryExhaustedError as exc:
                    msg = f"Pricing API request failed for hotel {hotel_id}: {exc.cause}"
                    raise ExternalApiError(msg, retry_count=exc.retry_count) from exc.cause
                except Exception as exc:
                    msg = f"Pricing API request failed for hotel {hotel_id}: {exc}"
                    raise ExternalApiError(msg, retry_count=retry_count) from exc
                duration = time.perf_counter() - start
                EXTERNAL_API_DURATION_SECONDS.observe(duration)
                logger.info(
                    "pricing_api_fetch_completed",
                    hotel_id=hotel_id,
                    external_api_duration=duration,
                    retry_count=retry_count,
                )
                return result, retry_count, duration
            finally:
                ACTIVE_EXTERNAL_REQUESTS.dec()
