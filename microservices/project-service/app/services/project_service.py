
from datetime import date
from uuid import uuid4

from boto3.dynamodb.conditions import Key
from botocore.exceptions import ClientError

from app.database import project_table
from app.services.manager_client import get_manager_by_id


def create_project(project_data: dict):
    """
    Creates a project after validating the assigned Manager.
    """

    manager_id = project_data["manager_id"]

    manager = get_manager_by_id(manager_id)

    if manager is None:
        raise ValueError("The assigned Manager does not exist.")

    start_date = project_data["start_date"]
    end_date = project_data["end_date"]

    if end_date < start_date:
        raise ValueError(
            "Project end date cannot be earlier than start date."
        )

    project_id = f"PROJ-{uuid4().hex[:8].upper()}"

    project = {
        "project_id": project_id,
        "project_name": project_data["project_name"],
        "manager_id": manager_id,
        "status": project_data["status"],
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat(),
    }

    project_table.put_item(
        Item=project,
        ConditionExpression="attribute_not_exists(project_id)",
    )

    return project


def get_project_by_id(project_id: str):
    """
    Retrieves a project using its project_id.
    """

    response = project_table.get_item(
        Key={"project_id": project_id}
    )

    return response.get("Item")


def get_all_projects():
    """
    Retrieves all projects from DynamoDB using pagination.
    """

    projects = []
    scan_kwargs = {}

    while True:
        response = project_table.scan(**scan_kwargs)

        projects.extend(response.get("Items", []))

        last_evaluated_key = response.get("LastEvaluatedKey")

        if not last_evaluated_key:
            break

        scan_kwargs["ExclusiveStartKey"] = last_evaluated_key

    return projects


def get_projects_by_manager(manager_id: str):
    """
    Retrieves all projects assigned to a particular Manager.
    """

    projects = []
    query_kwargs = {
        "IndexName": "GSI1",
        "KeyConditionExpression": Key("manager_id").eq(manager_id),
    }

    while True:
        response = project_table.query(**query_kwargs)

        projects.extend(response.get("Items", []))

        last_evaluated_key = response.get("LastEvaluatedKey")

        if not last_evaluated_key:
            break

        query_kwargs["ExclusiveStartKey"] = last_evaluated_key

    return projects


def update_project(
    project_id: str,
    project_data,
    partial: bool = False,
    allow_manager_change: bool = False,
):
    """
    Updates a project.

    PUT:
    Requires all editable fields.

    PATCH:
    Updates only supplied fields.
    """

    response = project_table.get_item(
        Key={"project_id": project_id}
    )

    existing_project = response.get("Item")

    if not existing_project:
        return None

    update_data = project_data.model_dump(
        exclude_unset=True
    )

    allowed_fields = {
        "project_name",
        "manager_id",
        "status",
        "start_date",
        "end_date",
    }

    if not update_data:
        return existing_project

    invalid_fields = set(update_data) - allowed_fields

    if invalid_fields:
        raise ValueError("Invalid project update fields.")

    if not partial:
        required_fields = {
            "project_name",
            "status",
            "start_date",
            "end_date",
        }

        if allow_manager_change:
            required_fields.add("manager_id")

        missing_fields = required_fields - set(update_data)

        if missing_fields:
            raise ValueError(
                f"Missing required fields: {sorted(missing_fields)}"
            )

    if any(value is None for value in update_data.values()):
        raise ValueError("Project fields cannot be null.")

    if "manager_id" in update_data:
        if not allow_manager_change:
            raise PermissionError(
                "Only administrators can change the assigned Manager."
            )

        manager = get_manager_by_id(update_data["manager_id"])

        if manager is None:
            raise ValueError("The assigned Manager does not exist.")

    start_date = update_data.get(
        "start_date",
        existing_project["start_date"],
    )

    end_date = update_data.get(
        "end_date",
        existing_project["end_date"],
    )

    if isinstance(start_date, date):
        start_date = start_date.isoformat()

    if isinstance(end_date, date):
        end_date = end_date.isoformat()

    if end_date < start_date:
        raise ValueError(
            "Project end date cannot be earlier than start date."
        )

    update_expression = []
    expression_attribute_names = {}
    expression_attribute_values = {}

    for field, value in update_data.items():
        if isinstance(value, date):
            value = value.isoformat()

        update_expression.append(f"#{field} = :{field}")

        expression_attribute_names[f"#{field}"] = field
        expression_attribute_values[f":{field}"] = value

    try:
        response = project_table.update_item(
            Key={"project_id": project_id},
            UpdateExpression="SET " + ", ".join(update_expression),
            ExpressionAttributeNames=expression_attribute_names,
            ExpressionAttributeValues=expression_attribute_values,
            ConditionExpression="attribute_exists(project_id)",
            ReturnValues="ALL_NEW",
        )

        return response["Attributes"]

    except ClientError as error:
        error_code = error.response.get(
            "Error", {}
        ).get("Code")

        if error_code == "ConditionalCheckFailedException":
            return None

        raise


def delete_project(project_id: str):
    """
    Deletes a project using its project_id.

    Returns the deleted project, or None if it does not exist.
    """

    try:
        response = project_table.delete_item(
            Key={"project_id": project_id},
            ConditionExpression="attribute_exists(project_id)",
            ReturnValues="ALL_OLD",
        )

        return response.get("Attributes")

    except ClientError as error:
        error_code = error.response.get(
            "Error", {}
        ).get("Code")

        if error_code == "ConditionalCheckFailedException":
            return None

        raise
