"""Price list generation task handler."""

import json
import time
import uuid
from datetime import UTC, datetime
from typing import Any

from aio_pika.abc import AbstractIncomingMessage
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.clients.exceptions import ExternalApiError
from app.clients.pricing_api import PricingApiClient
from app.clients.redis_lock import RedisLock
from app.core.logging import bind_log_context, clear_log_context, get_logger
from app.core.metrics import GENERATION_DURATION_SECONDS
from app.db.redis import get_redis_client
from app.repositories.cache_repository import CacheRepository
from app.repositories.generation_repository import GenerationRepository
from app.services.cache import CacheService
from app.services.renderer import HtmlRenderer
from app.utils.pricing import filter_by_program

logger = get_logger(__name__)


class GenerationTaskHandler:
    """Processes a single price list generation message from RabbitMQ."""

    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        pricing_client: PricingApiClient,
        renderer: HtmlRenderer,
    ) -> None:
        self._session_factory = session_factory
        self._pricing_client = pricing_client
        self._renderer = renderer

    async def handle(self, message: AbstractIncomingMessage) -> None:
        """Execute the full generation pipeline for one message."""
        clear_log_context()
        start = time.perf_counter()
        payload = json.loads(message.body.decode())
        task_id = uuid.UUID(payload["task_id"])
        hotel_id = payload["hotel_id"]
        program_id = payload["program_id"]

        bind_log_context(task_id=str(task_id), hotel_id=hotel_id, program_id=program_id)
        logger.info("generation_started")

        redis_client = await get_redis_client()
        lock = RedisLock(redis_client)
        cache_repo = CacheRepository(redis_client)
        cache_service = CacheService(cache_repo)

        async with lock.acquire(hotel_id, program_id) as acquired:
            if not acquired:
                logger.info("generation_skipped_lock_not_acquired")
                await message.ack()
                return

            try:
                async with self._session_factory() as session:
                    generation_repo = GenerationRepository(session)
                    await generation_repo.set_processing(task_id)

                    raw_data, retry_count, api_duration = await self._pricing_client.fetch_hotel_prices(
                        hotel_id
                    )
                    bind_log_context(
                        external_api_duration=api_duration,
                        retry_count=retry_count,
                    )

                    filtered = filter_by_program(raw_data, program_id)
                    if not filtered:
                        msg = f"No pricing data found for program {program_id}"
                        raise ExternalApiError(msg, retry_count=retry_count)

                    fetched_at = datetime.now(UTC)
                    serializable: dict[str, Any] = {
                        key: [period.model_dump(mode="json") for period in periods]
                        for key, periods in filtered.items()
                    }
                    await generation_repo.save_raw_json(task_id, serializable, fetched_at)

                    generated_at = datetime.now(UTC)
                    html = self._renderer.render(hotel_id, program_id, filtered, generated_at)
                    await cache_service.store_price_list(
                        hotel_id,
                        program_id,
                        html,
                        generated_at,
                        str(task_id),
                    )
                    await generation_repo.mark_completed(task_id, generated_at)
                    await session.commit()

                await cache_repo.clear_processing(hotel_id, program_id)
                duration = time.perf_counter() - start
                GENERATION_DURATION_SECONDS.observe(duration)
                bind_log_context(generation_duration=duration)
                logger.info("generation_completed", generation_duration=duration)
                await message.ack()

            except Exception as exc:
                duration = time.perf_counter() - start
                GENERATION_DURATION_SECONDS.observe(duration)
                bind_log_context(generation_duration=duration)
                logger.exception("generation_failed", error=str(exc))

                async with self._session_factory() as session:
                    generation_repo = GenerationRepository(session)
                    await generation_repo.mark_failed(task_id, str(exc))
                    await session.commit()

                await cache_repo.clear_processing(hotel_id, program_id)
                await message.ack()
