
from boto3.dynamodb.conditions import Attr, Key


class DynamoDBEngineerRepository:
    def __init__(self, table):
        self.table = table

    # ---------------------------------------------------------
    # READ OPERATIONS
    # ---------------------------------------------------------

    async def get_by_id(self, engineer_id: str):
        response = await self.table.get_item(
            Key={
                "PK": f"ENGINEER#{engineer_id}",
                "SK": "PROFILE",
            },
            ConsistentRead=True,
        )

        return response.get("Item")

    async def get_by_cognito_user_id(self, cognito_user_id: str):
        response = await self.table.query(
            IndexName="GSI1",
            KeyConditionExpression=(
                Key("GSI1PK").eq(f"COGNITO#{cognito_user_id}")
                & Key("GSI1SK").eq("ENGINEER")
            ),
        )

        items = response.get("Items", [])

        return items[0] if items else None

    async def get_by_department(self, department: str):
        items = []
        last_evaluated_key = None

        while True:
            query_kwargs = {
                "IndexName": "GSI4",
                "KeyConditionExpression": Key("GSI4PK").eq(
                    f"DEPARTMENT#{department}"
                ),
            }

            if last_evaluated_key:
                query_kwargs["ExclusiveStartKey"] = last_evaluated_key

            response = await self.table.query(**query_kwargs)

            items.extend(response.get("Items", []))

            last_evaluated_key = response.get("LastEvaluatedKey")

            if not last_evaluated_key:
                break

        return items

    async def get_all(self):
        items = []
        last_evaluated_key = None

        while True:
            scan_kwargs = {
                "FilterExpression": (
                    Attr("PK").begins_with("ENGINEER#")
                    & Attr("SK").eq("PROFILE")
                )
            }

            if last_evaluated_key:
                scan_kwargs["ExclusiveStartKey"] = last_evaluated_key

            response = await self.table.scan(**scan_kwargs)

            items.extend(response.get("Items", []))

            last_evaluated_key = response.get("LastEvaluatedKey")

            if not last_evaluated_key:
                break

        return items

    # ---------------------------------------------------------
    # CREATE ENGINEER
    # ---------------------------------------------------------

    async def create(self, engineer_data: dict):
        item = engineer_data.copy()

        # Initialize allocation concurrency version.
        # New Engineers start at version 0.
        item["allocation_version"] = 0

        cognito_user_id = item.get("cognito_user_id")

        if cognito_user_id:
            gsi1_pk = f"COGNITO#{cognito_user_id}"
        else:
            gsi1_pk = f"EMP#{item['employee_number']}"

        item.update({
            "PK": f"ENGINEER#{item['engineer_id']}",
            "SK": "PROFILE",
            "GSI1PK": gsi1_pk,
            "GSI1SK": "ENGINEER",
            "GSI4PK": f"DEPARTMENT#{item['department']}",
            "GSI4SK": f"ENGINEER#{item['engineer_id']}",
        })

        await self.table.put_item(
            Item=item,
            ConditionExpression=(
                "attribute_not_exists(PK) "
                "AND attribute_not_exists(SK)"
            ),
        )

        return item

    # ---------------------------------------------------------
    # UPDATE ENGINEER
    # ---------------------------------------------------------

    async def update(self, engineer_id: str, engineer_data: dict):
        existing = await self.get_by_id(engineer_id)

        if existing is None:
            return None

        if not engineer_data:
            return existing

        updated_data = {
            **existing,
            **engineer_data,
        }

        cognito_user_id = updated_data.get("cognito_user_id")

        if cognito_user_id:
            gsi1_pk = f"COGNITO#{cognito_user_id}"
        else:
            gsi1_pk = f"EMP#{updated_data['employee_number']}"

        changes = engineer_data.copy()

        # Protect the allocation concurrency version.
        # Only transactional allocation operations may change it.
        changes.pop("allocation_version", None)

        changes["GSI1PK"] = gsi1_pk
        changes["GSI1SK"] = "ENGINEER"
        changes["GSI4PK"] = (
            f"DEPARTMENT#{updated_data['department']}"
        )
        changes["GSI4SK"] = f"ENGINEER#{engineer_id}"

        updates = []
        expression_names = {}
        expression_values = {}

        for key, value in changes.items():
            attribute_name = f"#{key}"
            attribute_value = f":{key}"

            updates.append(
                f"{attribute_name} = {attribute_value}"
            )

            expression_names[attribute_name] = key
            expression_values[attribute_value] = value

        # No valid fields remain to update.
        if not updates:
            return existing

        response = await self.table.update_item(
            Key={
                "PK": f"ENGINEER#{engineer_id}",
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

    # ---------------------------------------------------------
    # DELETE ENGINEER
    # ---------------------------------------------------------

    async def delete(self, engineer_id: str):
        response = await self.table.delete_item(
            Key={
                "PK": f"ENGINEER#{engineer_id}",
                "SK": "PROFILE",
            },
            ConditionExpression=(
                "attribute_exists(PK) "
                "AND attribute_exists(SK)"
            ),
            ReturnValues="ALL_OLD",
        )

        return response.get("Attributes")
