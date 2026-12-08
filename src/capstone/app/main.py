
import time
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request, Depends
from fastapi.responses import JSONResponse

from .core.dynamodb import dynamodb_lifespan
from .core.exceptions import (
    ResourceNotFoundError,
    DuplicateResourceError,
    BusinessRuleError,
)
from .core.security import get_current_user, require_role

from .routers.engineer import router as employee_router
from .routers.project import router as project_router
from .routers.allocation import router as allocation_router
from .routers.audit import router as audit_router
from .routers.manager import router as manager_router


logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

LOG_FILE = Path(__file__).resolve().parents[2] / "app.log"

file_handler = logging.FileHandler(
    LOG_FILE,
    encoding="utf-8",
)
file_handler.setLevel(logging.INFO)

formatter = logging.Formatter(
    "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)

file_handler.setFormatter(formatter)

if not any(
    isinstance(handler, logging.FileHandler)
    for handler in logger.handlers
):
    logger.addHandler(file_handler)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Application startup initiated")

    try:
        async with dynamodb_lifespan(app):
            logger.info("Application started successfully")
            yield

    except Exception:
        logger.exception("Application startup or runtime failure")
        raise

    finally:
        logger.info("Application shutdown completed")


app = FastAPI(
    lifespan=lifespan,
    swagger_ui_init_oauth={
        "clientId": "3k36inphvan4v6j8udhl5k0d40",
        "usePkceWithAuthorizationCodeGrant": True,
    },
)

@app.middleware("http")
async def log_requests(request: Request, call_next):
    start_time = time.perf_counter()

    try:
        response = await call_next(request)

        duration = time.perf_counter() - start_time

        logger.info(
            "%s %s - Status: %s - Duration: %.3fs",
            request.method,
            request.url.path,
            response.status_code,
            duration,
        )

        return response

    except Exception:
        logger.exception(
            "Request failed: %s %s",
            request.method,
            request.url.path,
        )
        raise

@app.exception_handler(ResourceNotFoundError)
async def not_found_exception_handler(
    request: Request,
    exc: ResourceNotFoundError,
):
    logger.warning("%s - %s", request.url.path, exc)

    return JSONResponse(
        status_code=404,
        content={
            "detail": str(exc) or "Resource not found"
        },
    )


@app.exception_handler(DuplicateResourceError)
async def duplicate_exception_handler(
    request: Request,
    exc: DuplicateResourceError,
):
    logger.warning("%s - %s", request.url.path, exc)

    return JSONResponse(
        status_code=409,
        content={
            "detail": str(exc) or "Resource already exists"
        },
    )


@app.exception_handler(BusinessRuleError)
async def business_rule_exception_handler(
    request: Request,
    exc: BusinessRuleError,
):
    logger.warning("%s - %s", request.url.path, exc)

    return JSONResponse(
        status_code=exc.status_code,
        content={
            "detail": str(exc) or "Business rule violation"
        },
    )


@app.exception_handler(Exception)
async def unexpected_exception_handler(
    request: Request,
    exc: Exception,
):
    logger.exception(
        "Unexpected error on %s",
        request.url.path,
    )

    return JSONResponse(
        status_code=500,
        content={
            "detail": "Internal server error"
        },
    )

@app.get("/auth-test")
async def auth_test(
    current_user: dict = Depends(get_current_user),
):
    return {
        "message": "JWT verified successfully",
        "user_id": current_user.get("sub"),
        "groups": current_user.get("cognito:groups", []),
    }


@app.get("/admin-test")
async def admin_test(
    current_user: dict = Depends(require_role(["Admin"])),
):
    return {
        "message": "Admin access granted",
        "user_id": current_user.get("sub"),
    }

@app.get("/test-server-error")
async def test_server_error():
    raise RuntimeError(
        "Database password or internal details"
    )

@app.get("/")
async def root():
    return {
        "message": "Hello World"
    }

app.include_router(employee_router)
app.include_router(project_router)
app.include_router(allocation_router)
app.include_router(audit_router)
app.include_router(manager_router)
