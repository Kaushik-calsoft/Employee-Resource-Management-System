
from contextlib import suppress
from datetime import UTC, datetime
from uuid import uuid4

from app.database import manager_table
from app.models import ManagerCreate
from app.services.cognito_service import (
    create_manager_cognito_user,
    delete_cognito_user,
)


def create_manager(manager_data: ManagerCreate):
    manager_id = f"MGR-{uuid4()}"

    # Create Cognito account and retrieve its sub.
    cognito_user_id = create_manager_cognito_user(
        email=str(manager_data.manager_email),
        name=manager_data.name,
    )

    current_time = datetime.now(UTC).isoformat()

    manager_record = {
        "manager_id": manager_id,
        "name": manager_data.name,
        "manager_email": str(manager_data.manager_email),
        "cognito_user_id": cognito_user_id,
        "created_at": current_time,
        "updated_at": current_time,
    }

    try:
        manager_table.put_item(
            Item=manager_record,
            ConditionExpression="attribute_not_exists(manager_id)",
        )

    except Exception as exc:
        # Roll back Cognito account if DynamoDB persistence fails.
        with suppress(Exception):
            delete_cognito_user(cognito_user_id)
        
        raise RuntimeError(
            "Manager creation failed while saving the database record."
        ) from exc

    return manager_record


def delete_manager(manager_id: str):
    """
    Deletes a Manager's Cognito account and DynamoDB record.
    """

    response = manager_table.get_item(
        Key={"manager_id": manager_id}
    )

    manager = response.get("Item")

    if not manager:
        raise ValueError("Manager not found.")

    cognito_user_id = manager.get("cognito_user_id")

    if not cognito_user_id:
        raise RuntimeError(
            "Manager record does not contain a Cognito user ID."
        )

    delete_cognito_user(cognito_user_id)

    manager_table.delete_item(
        Key={"manager_id": manager_id},
        ConditionExpression="attribute_exists(manager_id)",
    )

    return manager


def get_manager(manager_id: str):
    """
    Retrieves a Manager using manager_id.
    """

    response = manager_table.get_item(
        Key={"manager_id": manager_id}
    )

    manager = response.get("Item")

    if not manager:
        raise ValueError("Manager not found.")

    return manager


def get_manager_by_cognito_sub(cognito_user_id: str):
    """
    Retrieves a Manager using Cognito user ID through GSI1.
    """

    response = manager_table.query(
        IndexName="GSI1",
        KeyConditionExpression="cognito_user_id = :cognito_user_id",
        ExpressionAttributeValues={
            ":cognito_user_id": cognito_user_id,
        },
    )

    managers = response.get("Items", [])

    return managers[0] if managers else None
