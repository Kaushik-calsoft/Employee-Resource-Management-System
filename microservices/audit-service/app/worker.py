import asyncio
import contextlib
import logging

from app.services.sqs_consumer import consume_audit_messages

logger = logging.getLogger(__name__)


async def run_audit_worker(stop_event: asyncio.Event):
    logger.info("Audit background worker started.")

    try:
        while not stop_event.is_set():
            try:
                await asyncio.to_thread(
                    consume_audit_messages
                )

            except asyncio.CancelledError:
                logger.info(
                    "Audit worker received cancellation request."
                )
                raise

            except Exception:
                logger.exception(
                    "Audit worker encountered an unexpected error."
                )

                with contextlib.suppress(TimeoutError):
                    await asyncio.wait_for(
                        stop_event.wait(),
                        timeout=5,
                    )

    finally:
        logger.info("Audit background worker stopped.")
