
from boto3.dynamodb.conditions import Attr, Key


class DynamoDBAllocationRepository:
    def __init__(self, table):
        self.table = table

    # Build the canonical allocation record.
    def _build_allocation_item(self, allocation_data: dict):
        allocation_id = allocation_data["allocation_id"]

        return {
            **allocation_data,
            "PK": f"ALLOCATION#{allocation_id}",
            "SK": "PROFILE",
            "GSI1PK": f"ENGINEER#{allocation_data['engineer_id']}",
            "GSI1SK": (
                f"ALLOCATION#{allocation_data['start_date']}"
                f"#{allocation_id}"
            ),
            "GSI2PK": f"PROJECT#{allocation_data['project_id']}",
            "GSI2SK": (
                f"ALLOCATION#{allocation_data['start_date']}"
                f"#{allocation_id}"
            ),
        }

    # Get one allocation by ID.
    async def get_by_id(self, allocation_id: str):
        response = await self.table.get_item(
            Key={
                "PK": f"ALLOCATION#{allocation_id}",
                "SK": "PROFILE",
            },
            ConsistentRead=True,
        )

        return response.get("Item")

    # Get all allocations belonging to an engineer.
    async def get_by_engineer_id(self, engineer_id: str):
        items = []

        query_params = {
            "IndexName": "GSI1",
            "KeyConditionExpression": Key("GSI1PK").eq(
                f"ENGINEER#{engineer_id}"
            ),
        }

        while True:
            response = await self.table.query(**query_params)

            items.extend(response.get("Items", []))

            last_key = response.get("LastEvaluatedKey")

            if not last_key:
                break

            query_params["ExclusiveStartKey"] = last_key

        return items

    # Get all allocations belonging to a project.
    async def get_by_project_id(self, project_id: str):
        items = []

        query_params = {
            "IndexName": "GSI2",
            "KeyConditionExpression": Key("GSI2PK").eq(
                f"PROJECT#{project_id}"
            ),
        }

        while True:
            response = await self.table.query(**query_params)

            items.extend(response.get("Items", []))

            last_key = response.get("LastEvaluatedKey")

            if not last_key:
                break

            query_params["ExclusiveStartKey"] = last_key

        return items

    # Get all canonical allocation records.
    async def get_all(self):
        items = []

        scan_params = {
            "FilterExpression": Attr("PK").begins_with(
                "ALLOCATION#"
            )
        }

        while True:
            response = await self.table.scan(**scan_params)

            items.extend(response.get("Items", []))

            last_key = response.get("LastEvaluatedKey")

            if not last_key:
                break

            scan_params["ExclusiveStartKey"] = last_key

        return items

    # CREATE ALLOCATION
    async def create(self, allocation_data: dict):
        item = self._build_allocation_item(allocation_data)

        await self.table.put_item(
            Item=item,
            ConditionExpression=(
                "attribute_not_exists(PK) "
                "AND attribute_not_exists(SK)"
            ),
        )

        return item

    # UPDATE ALLOCATION
    async def update(
        self,
        allocation_id: str,
        allocation_data: dict,
    ):
        existing = await self.get_by_id(allocation_id)

        if existing is None:
            return None

        if not allocation_data:
            return existing

        updated_data = {
            **existing,
            **allocation_data,
        }

        # Recalculate GSI attributes if engineer, project,
        # or allocation dates have changed.
        updated_data["GSI1PK"] = (
            f"ENGINEER#{updated_data['engineer_id']}"
        )

        updated_data["GSI1SK"] = (
            f"ALLOCATION#{updated_data['start_date']}"
            f"#{allocation_id}"
        )

        updated_data["GSI2PK"] = (
            f"PROJECT#{updated_data['project_id']}"
        )

        updated_data["GSI2SK"] = (
            f"ALLOCATION#{updated_data['start_date']}"
            f"#{allocation_id}"
        )

        updates = []
        expression_names = {}
        expression_values = {}

        for key, value in allocation_data.items():
            attribute_name = f"#{key}"
            attribute_value = f":{key}"

            updates.append(
                f"{attribute_name} = {attribute_value}"
            )

            expression_names[attribute_name] = key
            expression_values[attribute_value] = value

        for key in ("GSI1PK", "GSI1SK", "GSI2PK", "GSI2SK"):
            attribute_name = f"#{key}"
            attribute_value = f":{key}"

            updates.append(
                f"{attribute_name} = {attribute_value}"
            )

            expression_names[attribute_name] = key
            expression_values[attribute_value] = updated_data[key]

        response = await self.table.update_item(
            Key={
                "PK": f"ALLOCATION#{allocation_id}",
                "SK": "PROFILE",
            },
            ConditionExpression=(
                "attribute_exists(PK) "
                "AND attribute_exists(SK)"
            ),
            UpdateExpression="SET " + ", ".join(updates),
            ExpressionAttributeNames=expression_names,
            ExpressionAttributeValues=expression_values,
            ReturnValues="ALL_NEW",
        )

        return response.get("Attributes")

    # DELETE ALLOCATION
    async def delete(self, allocation_id: str):
        response = await self.table.delete_item(
            Key={
                "PK": f"ALLOCATION#{allocation_id}",
                "SK": "PROFILE",
            },
            ConditionExpression=(
                "attribute_exists(PK) "
                "AND attribute_exists(SK)"
            ),
            ReturnValues="ALL_OLD",
        )

        return response.get("Attributes")
