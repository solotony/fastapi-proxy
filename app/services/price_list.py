"""Price list business logic service."""

import uuid
from dataclasses import dataclass
from typing import Literal

from app.core.logging import bind_log_context, get_logger
from app.core.metrics import CACHE_HITS_TOTAL, CACHE_MISS_TOTAL, STALE_CACHE_HITS_TOTAL
from app.clients.redis_lock import RedisLock
from app.repositories.cache_repository import CacheRepository
from app.repositories.generation_repository import GenerationRepository
from app.services.cache import CacheService
from app.services.protocols import TaskPublisher

logger = get_logger(__name__)


@dataclass(frozen=True)
class PriceListHtmlResult:
    """GET /price-lists result with fresh or stale HTML."""

    kind: Literal["html"]
    html: str
    cache_hit: bool
    cache_stale: bool


@dataclass(frozen=True)
class PriceListProcessingResult:
    """GET /price-lists result when generation is in progress."""

    kind: Literal["processing"]
    task_id: uuid.UUID | None = None


@dataclass(frozen=True)
class PriceListAcceptedResult:
    """POST /price-lists result when task is accepted."""

    kind: Literal["accepted"]
    task_id: uuid.UUID


PriceListResult = PriceListHtmlResult | PriceListProcessingResult | PriceListAcceptedResult


class PriceListService:
    """Orchestrates price list retrieval and generation task lifecycle."""

    def __init__(
        self,
        cache_service: CacheService,
        cache_repo: CacheRepository,
        generation_repo: GenerationRepository,
        task_publisher: TaskPublisher,
        redis_lock: RedisLock,
    ) -> None:
        self._cache_service = cache_service
        self._cache_repo = cache_repo
        self._generation_repo = generation_repo
        self._task_publisher = task_publisher
        self._redis_lock = redis_lock

    async def create_generation_task(
        self,
        hotel_id: str,
        program_id: str,
    ) -> PriceListAcceptedResult:
        """Create or return an existing generation task."""
        bind_log_context(hotel_id=hotel_id, program_id=program_id)

        async with self._redis_lock.acquire(hotel_id, program_id) as acquired:
            if not acquired or await self._is_generation_active(hotel_id, program_id):
                existing = await self._generation_repo.get_by_hotel_program(hotel_id, program_id)
                task_id = existing.id if existing else uuid.uuid4()
                logger.info("generation_already_active", task_id=str(task_id))
                return PriceListAcceptedResult(kind="accepted", task_id=task_id)

            record = await self._generation_repo.create_or_reset(hotel_id, program_id)
            await self._cache_repo.set_processing(hotel_id, program_id)
            await self._task_publisher.publish_generation_task(record.id, hotel_id, program_id)

            bind_log_context(task_id=str(record.id))
            logger.info("generation_task_created", task_id=str(record.id))
            return PriceListAcceptedResult(kind="accepted", task_id=record.id)

    async def get_price_list(self, hotel_id: str, program_id: str) -> PriceListResult:
        """Retrieve a price list implementing stale-while-revalidate semantics."""
        bind_log_context(hotel_id=hotel_id, program_id=program_id)

        cache_result = await self._cache_service.get_cached_price_list(hotel_id, program_id)

        if cache_result.html is not None and not cache_result.cache_stale:
            CACHE_HITS_TOTAL.inc()
            bind_log_context(cache_hit=True, cache_stale=False)
            logger.info("cache_hit")
            return PriceListHtmlResult(
                kind="html",
                html=cache_result.html,
                cache_hit=True,
                cache_stale=False,
            )

        if cache_result.html is not None and cache_result.cache_stale:
            STALE_CACHE_HITS_TOTAL.inc()
            bind_log_context(cache_hit=False, cache_stale=True)
            logger.info("stale_cache_hit")
            await self.trigger_background_refresh(hotel_id, program_id)
            return PriceListHtmlResult(
                kind="html",
                html=cache_result.html,
                cache_hit=False,
                cache_stale=True,
            )

        CACHE_MISS_TOTAL.inc()
        bind_log_context(cache_hit=False, cache_stale=False)
        logger.info("cache_miss")

        if await self._is_generation_active(hotel_id, program_id):
            existing = await self._generation_repo.get_by_hotel_program(hotel_id, program_id)
            return PriceListProcessingResult(kind="processing", task_id=existing.id if existing else None)

        await self.create_generation_task(hotel_id, program_id)
        return PriceListProcessingResult(kind="processing")

    async def trigger_background_refresh(self, hotel_id: str, program_id: str) -> None:
        """Enqueue a background refresh without blocking the caller."""
        async with self._redis_lock.acquire(hotel_id, program_id) as acquired:
            if not acquired or await self._is_generation_active(hotel_id, program_id):
                logger.info("background_refresh_skipped_already_active")
                return

            record = await self._generation_repo.create_or_reset(hotel_id, program_id)
            await self._cache_repo.set_processing(hotel_id, program_id)
            await self._task_publisher.publish_generation_task(record.id, hotel_id, program_id)
            logger.info("background_refresh_triggered", task_id=str(record.id))

    async def _is_generation_active(self, hotel_id: str, program_id: str) -> bool:
        """Check Redis and DB for an active generation."""
        if await self._cache_repo.is_processing(hotel_id, program_id):
            return True
        return await self._generation_repo.is_processing(hotel_id, program_id)
