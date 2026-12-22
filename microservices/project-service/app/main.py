
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI

from app.routes.project import router as project_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Manages resources throughout the Project Service lifecycle.
    """

    # Create the shared HTTP client during application startup.
    app.state.manager_http_client = httpx.Client(
        timeout=httpx.Timeout(
            connect=2.0,
            read=5.0,
            write=5.0,
            pool=2.0,
        )
    )

    try:
        yield

    finally:
        # Close the HTTP client during application shutdown.
        app.state.manager_http_client.close()


app = FastAPI(
    title="Project Service",
    description="Independent Project Microservice",
    version="1.0.0",
    lifespan=lifespan,
)


app.include_router(project_router)


@app.get("/health", tags=["Health"])
def health_check():
    return {
        "service": "Project Service",
        "status": "healthy",
    }
