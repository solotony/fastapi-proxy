"""PostgreSQL repository for generation tasks."""

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.enums import GenerationStatus
from app.models.price_list_generation import PriceListGeneration


class GenerationRepository:
    """Data access for price list generation records in PostgreSQL."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_id(self, task_id: uuid.UUID) -> PriceListGeneration | None:
        """Fetch a generation record by primary key."""
        return await self._session.get(PriceListGeneration, task_id)

    async def get_by_hotel_program(
        self,
        hotel_id: str,
        program_id: str,
    ) -> PriceListGeneration | None:
        """Fetch the generation record for a hotel and program pair."""
        stmt = select(PriceListGeneration).where(
            PriceListGeneration.hotel_id == hotel_id,
            PriceListGeneration.program_id == program_id,
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def is_processing(self, hotel_id: str, program_id: str) -> bool:
        """Return True if a generation is pending or actively processing."""
        record = await self.get_by_hotel_program(hotel_id, program_id)
        if record is None:
            return False
        return record.status in (GenerationStatus.PENDING, GenerationStatus.PROCESSING)

    async def create_or_reset(
        self,
        hotel_id: str,
        program_id: str,
    ) -> PriceListGeneration:
        """Create a new generation record or reset an existing one to pending."""
        existing = await self.get_by_hotel_program(hotel_id, program_id)
        if existing is None:
            record = PriceListGeneration(
                hotel_id=hotel_id,
                program_id=program_id,
                status=GenerationStatus.PENDING,
            )
            self._session.add(record)
            await self._session.flush()
            return record

        existing.status = GenerationStatus.PENDING
        existing.raw_json = None
        existing.fetched_at = None
        existing.generated_at = None
        existing.error_message = None
        existing.updated_at = datetime.now(UTC)
        await self._session.flush()
        return existing

    async def set_processing(self, task_id: uuid.UUID) -> None:
        """Mark a task as actively processing."""
        stmt = (
            update(PriceListGeneration)
            .where(PriceListGeneration.id == task_id)
            .values(status=GenerationStatus.PROCESSING, updated_at=datetime.now(UTC))
        )
        await self._session.execute(stmt)
        await self._session.flush()

    async def save_raw_json(
        self,
        task_id: uuid.UUID,
        raw_json: dict[str, Any],
        fetched_at: datetime,
    ) -> None:
        """Persist fetched pricing JSON and timestamp."""
        stmt = (
            update(PriceListGeneration)
            .where(PriceListGeneration.id == task_id)
            .values(
                raw_json=raw_json,
                fetched_at=fetched_at,
                updated_at=datetime.now(UTC),
            )
        )
        await self._session.execute(stmt)
        await self._session.flush()

    async def mark_completed(self, task_id: uuid.UUID, generated_at: datetime) -> None:
        """Mark generation as successfully completed."""
        stmt = (
            update(PriceListGeneration)
            .where(PriceListGeneration.id == task_id)
            .values(
                status=GenerationStatus.COMPLETED,
                generated_at=generated_at,
                error_message=None,
                updated_at=datetime.now(UTC),
            )
        )
        await self._session.execute(stmt)
        await self._session.flush()

    async def mark_failed(self, task_id: uuid.UUID, error_message: str) -> None:
        """Mark generation as failed with an error message."""
        stmt = (
            update(PriceListGeneration)
            .where(PriceListGeneration.id == task_id)
            .values(
                status=GenerationStatus.FAILED,
                error_message=error_message,
                updated_at=datetime.now(UTC),
            )
        )
        await self._session.execute(stmt)
        await self._session.flush()

    async def reset_status(self, hotel_id: str, program_id: str) -> None:
        """Reset generation status after cache invalidation."""
        stmt = (
            update(PriceListGeneration)
            .where(
                PriceListGeneration.hotel_id == hotel_id,
                PriceListGeneration.program_id == program_id,
            )
            .values(
                status=GenerationStatus.PENDING,
                error_message=None,
                updated_at=datetime.now(UTC),
            )
        )
        await self._session.execute(stmt)
        await self._session.flush()
