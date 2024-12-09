"""Pytest configuration and shared fixtures."""

import pytest
import fakeredis.aioredis


@pytest.fixture
async def fake_redis() -> fakeredis.aioredis.FakeRedis:
    """Provide an in-memory Redis instance for tests."""
    client = fakeredis.aioredis.FakeRedis(decode_responses=True)
    yield client
    await client.aclose()
