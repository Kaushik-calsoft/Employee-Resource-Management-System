
from fastapi import FastAPI

from app.config import settings
from app.routes.engineers import router as engineers_router


app = FastAPI(
    title=settings.service_name,
    description="Independent Engineer Microservice",
    version="1.0.0",
)


app.include_router(engineers_router)


@app.get("/health", tags=["Health"])
def health_check():
    return {
        "service": settings.service_name,
        "status": "healthy",
    }
