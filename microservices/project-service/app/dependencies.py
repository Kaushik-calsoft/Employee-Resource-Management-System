
import hmac

import httpx
from fastapi import Depends, Header, HTTPException, Request, status

from app.config import INTERNAL_SERVICE_TOKEN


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
    if not user_sub or not user_sub.strip():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authenticated user information is missing.",
        )

    if not user_groups or not user_groups.strip():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authenticated user groups are missing.",
        )

    groups = list(
        dict.fromkeys(
            group.strip()
            for group in user_groups.split(",")
            if group.strip()
        )
    )

    if not groups:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authenticated user groups are invalid.",
        )

    return {
        "sub": user_sub.strip(),
        "groups": groups,
    }


def require_admin(
    current_user: dict = Depends(get_current_user),
):
    if "Admin" not in current_user["groups"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only administrators can perform this operation.",
        )

    return current_user


def require_project_manager(
    current_user: dict = Depends(get_current_user),
):
    if "ProjectManager" not in current_user["groups"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only project managers can perform this operation.",
        )

    return current_user


def require_admin_or_project_manager(
    current_user: dict = Depends(get_current_user),
):
    allowed_groups = {"Admin", "ProjectManager"}

    if not allowed_groups.intersection(current_user["groups"]):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied.",
        )

    return current_user


def require_internal_service(
    token: str | None = Header(
        default=None,
        alias="X-Internal-Service-Token",
    ),
):
    if (
        not token
        or not hmac.compare_digest(
            token,
            INTERNAL_SERVICE_TOKEN,
        )
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid internal service credentials.",
        )

    return True


def get_manager_http_client(request: Request) -> httpx.Client:
    return request.app.state.manager_http_client
