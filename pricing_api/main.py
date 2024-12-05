"""Mock Pricing API — placeholder for Phase 3."""

from fastapi import FastAPI

app = FastAPI(title="Mock Pricing API", version="1.0.0")


@app.get("/health")
async def health() -> dict[str, str]:
    """Liveness probe."""
    return {"status": "ok"}
