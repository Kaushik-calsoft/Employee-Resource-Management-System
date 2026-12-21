
from fastapi import Depends, Header, HTTPException, status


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
    """
    Extracts authenticated user information forwarded by API Gateway.
    """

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
    """
    Allows access only to administrators.
    """

    if "Admin" not in current_user["groups"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only administrators can perform this operation.",
        )

    return current_user


def require_project_manager(
    current_user: dict = Depends(get_current_user),
):
    """
    Allows access only to Project Managers.
    """

    if "ProjectManager" not in current_user["groups"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only project managers can perform this operation.",
        )

    return current_user


def require_admin_or_project_manager(
    current_user: dict = Depends(get_current_user),
):
    """
    Allows access to administrators and Project Managers.
    """

    allowed_groups = {"Admin", "ProjectManager"}

    if not allowed_groups.intersection(current_user["groups"]):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied.",
        )

    return current_user
