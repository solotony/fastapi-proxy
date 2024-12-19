"""Prometheus metrics endpoint."""

from fastapi import APIRouter, Request, Response
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest

from app.clients.rabbitmq import get_queue_message_count
from app.core.config import settings
from app.core.metrics import RABBITMQ_QUEUE_SIZE

router = APIRouter(tags=["metrics"])


@router.get("/metrics")
async def metrics(request: Request) -> Response:
    """Expose Prometheus metrics including live RabbitMQ queue size."""
    channel = getattr(request.app.state, "rabbitmq_channel", None)
    if channel is not None:
        try:
            count = await get_queue_message_count(channel, settings.rabbitmq_queue)
            RABBITMQ_QUEUE_SIZE.set(count)
        except Exception:
            RABBITMQ_QUEUE_SIZE.set(0)

    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)
