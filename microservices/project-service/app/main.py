from fastapi import FastAPI

from app.routes.project import router as project_router

app = FastAPI(
    title="Project Service",
    description="Independent Project Microservice",
    version="1.0.0",
)


app.include_router(project_router)


@app.get("/health", tags=["Health"])
def health_check():
    return {
        "service": "Project Service",
        "status": "healthy",
    }