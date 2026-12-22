
import hmac

from fastapi import Depends, Header, HTTPException, status

from app.config import settings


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
            detail="Authenticated user information is missing.",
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
    current_user: dict = Depends(get_current_user),
):
    if "Admin" not in current_user["groups"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only administrators can perform this operation.",
        )

    return current_user


def require_internal_service(
    token: str | None = Header(
        default=None,
        alias="X-Internal-Service-Token",
    ),
):
    expected_token = settings.internal_service_token.get_secret_value()

    if (
        not token
        or not hmac.compare_digest(
            token,
            expected_token,
        )
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid internal service credentials.",
        )

    return True
