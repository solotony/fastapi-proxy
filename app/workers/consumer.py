"""Background worker entry point — full implementation in Phase 5."""

import asyncio

from app.core.logging import get_logger, setup_logging

logger = get_logger(__name__)


async def main() -> None:
    """Block until shutdown; worker logic added in Phase 5."""
    setup_logging()
    logger.info("worker_scaffold_ready")
    await asyncio.Event().wait()


if __name__ == "__main__":
    asyncio.run(main())
