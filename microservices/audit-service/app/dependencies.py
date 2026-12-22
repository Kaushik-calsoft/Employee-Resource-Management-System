
import boto3
from fastapi import Depends, Header, HTTPException, status

from app.config import AUDIT_TABLE_NAME, AWS_REGION

dynamodb = boto3.resource(
    "dynamodb",
    region_name=AWS_REGION,
)

sqs_client = boto3.client(
    "sqs",
    region_name=AWS_REGION,
)


def get_audit_table():
    return dynamodb.Table(AUDIT_TABLE_NAME)


def get_sqs_client():
    return sqs_client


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
            detail="Only administrators can access audit history.",
        )

    return current_user
