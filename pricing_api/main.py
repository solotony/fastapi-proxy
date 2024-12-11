"""Mock external Pricing API service."""

import asyncio
import os
import random

from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse

from pricing_api.generator import generate_hotel_prices

app = FastAPI(title="Mock Pricing API", version="1.0.0")

MIN_DELAY = float(os.getenv("MOCK_MIN_DELAY_SECONDS", "30"))
MAX_DELAY = float(os.getenv("MOCK_MAX_DELAY_SECONDS", "300"))
ERROR_RATE = float(os.getenv("MOCK_ERROR_RATE", "0.15"))
TIMEOUT_RATE = float(os.getenv("MOCK_TIMEOUT_RATE", "0.05"))
TIMEOUT_DELAY = float(os.getenv("MOCK_TIMEOUT_DELAY_SECONDS", "400"))


@app.get("/health")
async def health() -> dict[str, str]:
    """Liveness probe."""
    return {"status": "ok"}


@app.get("/pricing/{hotel_id}/")
async def get_hotel_prices(hotel_id: str) -> JSONResponse:
    """Return all pricing data for a hotel after a simulated delay."""
    roll = random.random()

    if roll < TIMEOUT_RATE:
        await asyncio.sleep(TIMEOUT_DELAY)
        return JSONResponse(content={"detail": "timeout simulation"}, status_code=504)

    if roll < TIMEOUT_RATE + ERROR_RATE:
        status_code = random.choice([500, 503])
        raise HTTPException(status_code=status_code, detail="Simulated pricing API error")

    delay = random.uniform(MIN_DELAY, MAX_DELAY) if MAX_DELAY > 0 else 0.0
    await asyncio.sleep(delay)

    data = generate_hotel_prices(hotel_id)
    payload = {
        key: [period.model_dump(mode="json") for period in periods]
        for key, periods in data.items()
    }
    return JSONResponse(content=payload)
