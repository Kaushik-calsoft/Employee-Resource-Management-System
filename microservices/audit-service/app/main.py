
import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.routes.audit import router as audit_router
from app.worker import run_audit_worker

logging.basicConfig(level=logging.INFO)

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    stop_event = asyncio.Event()

    worker_task = asyncio.create_task(
        run_audit_worker(stop_event)
    )

    logger.info("Audit Service started.")

    try:
        yield
    finally:
        logger.info("Stopping Audit Service...")

        stop_event.set()

        await worker_task

        logger.info("Audit Service stopped.")


app = FastAPI(
    title="ERMS Audit Service",
    description="Asynchronous audit event processing service.",
    version="1.0.0",
    lifespan=lifespan,
)


app.include_router(audit_router)


@app.get("/health")
def health_check():
    return {
        "service": "audit-service",
        "status": "healthy",
    }
