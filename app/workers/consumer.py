"""Background worker RabbitMQ consumer."""

import asyncio

import aio_pika

from app.clients.pricing_api import PricingApiClient
from app.core.config import settings
from app.core.logging import get_logger, setup_logging
from app.db.redis import close_redis_client
from app.db.session import async_session_factory
from app.services.renderer import HtmlRenderer
from app.workers.handler import GenerationTaskHandler

logger = get_logger(__name__)


async def run_consumer() -> None:
    """Connect to RabbitMQ and consume generation tasks until interrupted."""
    setup_logging()
    pricing_client = PricingApiClient()
    handler = GenerationTaskHandler(
        session_factory=async_session_factory,
        pricing_client=pricing_client,
        renderer=HtmlRenderer(),
    )

    connection = await aio_pika.connect_robust(settings.rabbitmq_url)
    channel = await connection.channel()
    await channel.set_qos(prefetch_count=1)
    queue = await channel.declare_queue(settings.rabbitmq_queue, durable=True)

    logger.info("worker_started", queue=settings.rabbitmq_queue)

    try:
        async with queue.iterator() as queue_iter:
            async for message in queue_iter:
                await handler.handle(message)
    finally:
        await pricing_client.close()
        await connection.close()
        await close_redis_client()
        logger.info("worker_stopped")


async def main() -> None:
    """Entry point for the worker process."""
    await run_consumer()


if __name__ == "__main__":
    asyncio.run(main())
