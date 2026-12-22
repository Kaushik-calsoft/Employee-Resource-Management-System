import contextlib
from datetime import UTC, datetime
from uuid import uuid4

from boto3.dynamodb.conditions import Key
from botocore.exceptions import ClientError

from app.database import engineer_table
from app.exception import EngineerNotFoundError
from app.models import EngineerCreate, EngineerUpdate
from app.services.cognito_service import (
    create_engineer_cognito_user,
    delete_engineer_cognito_user,
)


def create_engineer(engineer_data: EngineerCreate):
    engineer_id = f"ENG-{uuid4()}"

    # Create Cognito account and retrieve its sub.
    cognito_user = create_engineer_cognito_user(
        email=str(engineer_data.email),
    )

    cognito_sub = cognito_user["user_sub"]

    current_time = datetime.now(UTC).isoformat()

    engineer_record = {
        "engineer_id": engineer_id,
        "first_name": engineer_data.first_name,
        "last_name": engineer_data.last_name,
        "email": str(engineer_data.email),
        "department": engineer_data.department,
        "status": engineer_data.status,
        "cognito_sub": cognito_sub,
        "created_at": current_time,
        "updated_at": current_time,
    }

    try:
        engineer_table.put_item(
            Item=engineer_record,
            ConditionExpression="attribute_not_exists(engineer_id)",
        )

    except Exception as exc:
        # Roll back Cognito account if DynamoDB persistence fails.
        with contextlib.suppress(Exception):
            delete_engineer_cognito_user(cognito_sub)

        raise RuntimeError(
            "Engineer creation failed while saving the database record."
        ) from exc

    return engineer_record


def delete_engineer(engineer_id: str):
    """
    Deletes an engineer's Cognito account and DynamoDB record.
    """

    response = engineer_table.get_item(
        Key={"engineer_id": engineer_id}
    )

    engineer = response.get("Item")

    if not engineer:
        raise ValueError("Engineer not found.")

    cognito_sub = engineer.get("cognito_sub")

    if not cognito_sub:
        raise RuntimeError(
            "Engineer record does not contain a Cognito sub."
        )

    # Delete the Cognito account first.
    delete_engineer_cognito_user(cognito_sub)

    # Delete the DynamoDB record after Cognito deletion succeeds.
    engineer_table.delete_item(
        Key={"engineer_id": engineer_id},
        ConditionExpression="attribute_exists(engineer_id)",
    )

    return engineer


def get_engineer(engineer_id: str):
    """
    Retrieves an engineer using engineer_id.
    """

    response = engineer_table.get_item(
        Key={"engineer_id": engineer_id}
    )

    engineer = response.get("Item")

    if not engineer:
        raise EngineerNotFoundError("Engineer not found.")

    return engineer


def get_all_engineers():
    """
    Retrieves all engineer records from DynamoDB using pagination.
    """

    engineers = []

    response = engineer_table.scan()
    engineers.extend(response.get("Items", []))

    while "LastEvaluatedKey" in response:
        response = engineer_table.scan(
            ExclusiveStartKey=response["LastEvaluatedKey"]
        )

        engineers.extend(response.get("Items", []))

    return engineers


def update_engineer(
    engineer_id: str,
    engineer_data: EngineerUpdate,
    partial: bool = False,
):
    """
    Updates an engineer using PUT or PATCH.

    partial=False: PUT - all editable fields are required.
    partial=True: PATCH - only supplied fields are updated.
    """

    allowed_fields = {
        "first_name",
        "last_name",
        "department",
        "status",
    }

    update_data = engineer_data.model_dump(exclude_unset=True)

    if not partial and set(update_data.keys()) != allowed_fields:
        raise ValueError(
            "PUT requires first_name, last_name, department, and status."
        )

    if not update_data:
        raise ValueError("At least one field must be provided.")

    if any(value is None for value in update_data.values()):
        raise ValueError("Update fields cannot be null.")

    current_time = datetime.now(UTC).isoformat()

    update_expressions = []
    expression_attribute_names = {}
    expression_attribute_values = {}

    for field, value in update_data.items():
        update_expressions.append(f"#{field} = :{field}")
        expression_attribute_names[f"#{field}"] = field
        expression_attribute_values[f":{field}"] = value

    update_expressions.append("#updated_at = :updated_at")
    expression_attribute_names["#updated_at"] = "updated_at"
    expression_attribute_values[":updated_at"] = current_time

    try:
        response = engineer_table.update_item(
            Key={"engineer_id": engineer_id},
            UpdateExpression="SET " + ", ".join(update_expressions),
            ExpressionAttributeNames=expression_attribute_names,
            ExpressionAttributeValues=expression_attribute_values,
            ConditionExpression="attribute_exists(engineer_id)",
            ReturnValues="ALL_NEW",
        )

    except ClientError as exc:
        error_code = exc.response["Error"]["Code"]

        if error_code == "ConditionalCheckFailedException":
            raise EngineerNotFoundError(
                "Engineer not found."
            ) from exc

        raise

    return response["Attributes"]

def get_engineer_by_cognito_sub(cognito_sub: str):
    """
    Retrieves an engineer using the Cognito sub GSI.
    """

    response = engineer_table.query(
        IndexName="GSI1",
        KeyConditionExpression=Key("cognito_sub").eq(cognito_sub),
        Limit=1,
    )

    engineers = response.get("Items", [])

    if not engineers:
        raise EngineerNotFoundError("Engineer not found.")

    return engineers[0]