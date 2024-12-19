"""RabbitMQ connection and task publishing."""

import json
import uuid
from typing import Any

import aio_pika
from aio_pika import DeliveryMode, Message
from aio_pika.abc import AbstractChannel, AbstractRobustConnection

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class RabbitMQTaskPublisher:
    """Publishes price list generation tasks to RabbitMQ."""

    def __init__(self, channel: AbstractChannel, queue_name: str) -> None:
        self._channel = channel
        self._queue_name = queue_name

    async def publish_generation_task(
        self,
        task_id: uuid.UUID,
        hotel_id: str,
        program_id: str,
    ) -> None:
        """Enqueue a generation task message."""
        payload: dict[str, Any] = {
            "task_id": str(task_id),
            "hotel_id": hotel_id,
            "program_id": program_id,
        }
        message = Message(
            body=json.dumps(payload).encode(),
            delivery_mode=DeliveryMode.PERSISTENT,
            content_type="application/json",
        )
        await self._channel.default_exchange.publish(
            message,
            routing_key=self._queue_name,
        )
        logger.info(
            "task_published",
            task_id=str(task_id),
            hotel_id=hotel_id,
            program_id=program_id,
        )


async def connect_rabbitmq() -> tuple[AbstractRobustConnection, AbstractChannel]:
    """Establish a robust RabbitMQ connection and declare the task queue."""
    connection = await aio_pika.connect_robust(settings.rabbitmq_url)
    channel = await connection.channel()
    await channel.declare_queue(settings.rabbitmq_queue, durable=True)
    return connection, channel


async def get_queue_message_count(channel: AbstractChannel, queue_name: str) -> int:
    """Return the current number of messages in the queue."""
    queue = await channel.declare_queue(queue_name, passive=True)
    return queue.declaration_result.message_count
