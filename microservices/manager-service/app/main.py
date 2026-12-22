
from fastapi import FastAPI

from app.routes.manager import router as manager_router

app = FastAPI(
    title="Manager Service",
    description="Microservice for managing Project Managers.",
    version="1.0.0",
)


@app.get("/health", tags=["Health"])
def health_check():
    return {
        "status": "healthy",
        "service": "Manager Service",
    }


app.include_router(manager_router)
