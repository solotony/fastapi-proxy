"""Service layer protocols for dependency injection."""

from typing import Protocol
import uuid


class TaskPublisher(Protocol):
    """Publishes price list generation tasks to a message queue."""

    async def publish_generation_task(
        self,
        task_id: uuid.UUID,
        hotel_id: str,
        program_id: str,
    ) -> None:
        """Enqueue a generation task for background processing."""
        ...
