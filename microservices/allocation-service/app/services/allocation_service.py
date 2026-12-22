
from boto3.dynamodb.conditions import Key
from botocore.exceptions import ClientError
from fastapi import HTTPException, status

from app.models import AllocationCreate, AllocationUpdate


def create_allocation(allocation: AllocationCreate, table):
    item = allocation.model_dump(mode="json")

    # Every new allocation starts at version 1.
    item["version"] = 1

    try:
        table.put_item(
            Item=item,
            ConditionExpression="attribute_not_exists(allocation_id)",
        )
    except ClientError as exc:
        error_code = exc.response["Error"]["Code"]

        if error_code == "ConditionalCheckFailedException":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Allocation already exists",
            ) from exc

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to create allocation",
        ) from exc

    return item


def get_allocation(allocation_id: str, table):
    try:
        response = table.get_item(
            Key={"allocation_id": allocation_id}
        )
    except ClientError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve allocation",
        ) from exc

    item = response.get("Item")

    if not item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Allocation not found",
        )

    # Support existing records created before versioning.
    item.setdefault("version", 1)

    return item


def get_allocations_by_engineer(engineer_id: str, table):
    try:
        response = table.query(
            IndexName="EngineerAllocationIndex",
            KeyConditionExpression=Key("engineer_id").eq(engineer_id),
        )
    except ClientError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve engineer allocations",
        ) from exc

    items = response.get("Items", [])

    for item in items:
        item.setdefault("version", 1)

    return items


def get_allocations_by_project(project_id: str, table):
    try:
        response = table.query(
            IndexName="ProjectAllocationIndex",
            KeyConditionExpression=Key("project_id").eq(project_id),
        )
    except ClientError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve project allocations",
        ) from exc

    items = response.get("Items", [])

    for item in items:
        item.setdefault("version", 1)

    return items


def update_allocation(
    allocation_id: str,
    allocation: AllocationUpdate,
    table,
):
    updates = allocation.model_dump(
        exclude_unset=True,
        mode="json",
    )

    if not updates:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No fields provided for update",
        )

    # Retrieve the existing allocation.
    existing_allocation = get_allocation(
        allocation_id,
        table,
    )

    # Merge existing values with supplied update values.
    updated_start_date = updates.get(
        "start_date",
        existing_allocation["start_date"],
    )

    updated_end_date = updates.get(
        "end_date",
        existing_allocation["end_date"],
    )

    # Validate the final date range.
    if updated_end_date < updated_start_date:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="End date cannot be earlier than start date",
        )

    # Read the version that this request is expected to update.
    current_version = existing_allocation.get("version", 1)
    new_version = current_version + 1

    expression_names = {}
    expression_values = {}
    update_expressions = []

    for field, value in updates.items():
        name_placeholder = f"#{field}"
        value_placeholder = f":{field}"

        expression_names[name_placeholder] = field
        expression_values[value_placeholder] = value

        update_expressions.append(
            f"{name_placeholder} = {value_placeholder}"
        )

    # Increment the version in the same atomic update.
    expression_names["#version"] = "version"
    expression_values[":new_version"] = new_version

    update_expressions.append(
        "#version = :new_version"
    )

    # Support both versioned records and older records
    # that do not yet have a version attribute.
    if "version" in existing_allocation:
        condition_expression = (
            "attribute_exists(allocation_id) "
            "AND #version = :expected_version"
        )

        expression_values[":expected_version"] = current_version
    else:
        condition_expression = (
            "attribute_exists(allocation_id) "
            "AND attribute_not_exists(#version)"
        )

    try:
        response = table.update_item(
            Key={"allocation_id": allocation_id},
            UpdateExpression="SET " + ", ".join(update_expressions),
            ExpressionAttributeNames=expression_names,
            ExpressionAttributeValues=expression_values,
            ConditionExpression=condition_expression,
            ReturnValues="ALL_NEW",
        )

        return response["Attributes"]

    except ClientError as exc:
        error_code = exc.response["Error"]["Code"]

        if error_code == "ConditionalCheckFailedException":
            # Determine whether the record was deleted or
            # another request updated its version.
            try:
                get_allocation(allocation_id, table)
            except HTTPException as get_error:
                if get_error.status_code == status.HTTP_404_NOT_FOUND:
                    raise get_error from exc
                raise

            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    "Allocation was modified by another request. "
                    "Please retrieve the latest allocation and retry."
                ),
            ) from exc

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update allocation",
        ) from exc


def delete_allocation(allocation_id: str, table):
    try:
        response = table.delete_item(
            Key={"allocation_id": allocation_id},
            ConditionExpression="attribute_exists(allocation_id)",
            ReturnValues="ALL_OLD",
        )

        return response["Attributes"]

    except ClientError as exc:
        error_code = exc.response["Error"]["Code"]

        if error_code == "ConditionalCheckFailedException":
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Allocation not found",
            ) from exc

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to delete allocation",
        ) from exc
