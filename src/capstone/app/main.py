
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Security

from .core.dynamodb import dynamodb_lifespan
from .core.exceptions import (
    ResourceNotFoundError,
    DuplicateResourceError,
    BusinessRuleError,
)

from .routers.engineer import router as employee_router
from .routers.project import router as project_router
from .routers.allocation import router as allocation_router
from .routers.audit import router as audit_router

from fastapi import FastAPI, Request, Depends
from .core.security import get_current_user
from .core.security import require_role


logging.basicConfig(
    filename="app.log",
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with dynamodb_lifespan(app):
        yield


app = FastAPI(
    lifespan=lifespan,
    swagger_ui_init_oauth={
        "clientId": "3k36inphvan4v6j8udhl5k0d40",
        "usePkceWithAuthorizationCodeGrant": True,
    },
)



@app.exception_handler(ResourceNotFoundError)
async def not_found_exception_handler(
    request: Request, exc: ResourceNotFoundError
):
    logger.warning("%s - %s", request.url.path, exc)
    return JSONResponse(
        status_code=404,
        content={"detail": str(exc) or "Resource not found"},
    )


@app.exception_handler(DuplicateResourceError)
async def duplicate_exception_handler(
    request: Request, exc: DuplicateResourceError
):
    logger.warning("%s - %s", request.url.path, exc)
    return JSONResponse(
        status_code=409,
        content={"detail": str(exc) or "Resource already exists"},
    )


@app.exception_handler(BusinessRuleError)
async def business_rule_exception_handler(
    request: Request, exc: BusinessRuleError
):
    logger.warning("%s - %s", request.url.path, exc)
    return JSONResponse(
        status_code=409,
        content={"detail": str(exc) or "Business rule violation"},
    )

@app.exception_handler(Exception)
async def unexpected_exception_handler(
    request: Request, exc: Exception
):
    logger.exception(
        "Unexpected error on %s",
        request.url.path,
    )
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error"},
    )

@app.get("/auth-test")
async def auth_test(
    current_user: dict = Depends(get_current_user)):
    return {
        "message": "JWT verified successfully",
        "user_id": current_user.get("sub"),
        "role": current_user.get("role"),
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
    raise RuntimeError("Database password or internal details")


@app.get("/")
async def root():
    return {"message": "Hello World"}


app.include_router(employee_router)
app.include_router(project_router)
app.include_router(allocation_router)
app.include_router(audit_router)
