
import boto3
import httpx
from fastapi import Depends, Header, HTTPException, Request, status

from app.config import AWS_REGION, ALLOCATION_TABLE_NAME


dynamodb = boto3.resource(
    "dynamodb",
    region_name=AWS_REGION,
)

allocation_table = dynamodb.Table(ALLOCATION_TABLE_NAME)


def get_allocation_table():
    return allocation_table


def get_project_http_client(
    request: Request,
) -> httpx.Client:
    return request.app.state.project_http_client


def get_manager_http_client(
    request: Request,
) -> httpx.Client:
    return request.app.state.manager_http_client


def get_engineer_http_client(
    request: Request,
) -> httpx.Client:
    return request.app.state.engineer_http_client


def get_current_user(
    user_sub: str | None = Header(
        default=None,
        alias="X-Authenticated-User-Sub",
    ),
    user_groups: str | None = Header(
        default=None,
        alias="X-Authenticated-User-Groups",
    ),
):
    if not user_sub or not user_groups:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication information is missing",
        )

    return {
        "sub": user_sub,
        "groups": [
            group.strip()
            for group in user_groups.split(",")
            if group.strip()
        ],
    }


def require_admin(
    current_user=Depends(get_current_user),
):
    if "Admin" not in current_user["groups"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required",
        )

    return current_user


def require_admin_or_project_manager(
    current_user=Depends(get_current_user),
):
    allowed_groups = {"Admin", "ProjectManager"}

    if not allowed_groups.intersection(current_user["groups"]):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin or ProjectManager access required",
        )

    return current_user
