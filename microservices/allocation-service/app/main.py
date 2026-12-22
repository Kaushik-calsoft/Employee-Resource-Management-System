
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI

from app.config import (
    ENGINEER_SERVICE_TIMEOUT,
    ENGINEER_SERVICE_URL,
    MANAGER_SERVICE_TIMEOUT,
    MANAGER_SERVICE_URL,
    PROJECT_SERVICE_TIMEOUT,
    PROJECT_SERVICE_URL,
)
from app.routes.allocation import router as allocation_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.project_http_client = httpx.Client(
        base_url=PROJECT_SERVICE_URL,
        timeout=PROJECT_SERVICE_TIMEOUT,
    )

    app.state.manager_http_client = httpx.Client(
        base_url=MANAGER_SERVICE_URL,
        timeout=MANAGER_SERVICE_TIMEOUT,
    )

    app.state.engineer_http_client = httpx.Client(
        base_url=ENGINEER_SERVICE_URL,
        timeout=ENGINEER_SERVICE_TIMEOUT,
    )

    yield

    app.state.project_http_client.close()
    app.state.manager_http_client.close()
    app.state.engineer_http_client.close()


app = FastAPI(
    title="Allocation Service",
    description="Independent Allocation Microservice",
    version="1.0.0",
    lifespan=lifespan,
)

app.include_router(allocation_router)


@app.get("/health", tags=["Health"])
def health_check():
    return {
        "service": "Allocation Service",
        "status": "healthy",
    }
