
from boto3.dynamodb.conditions import Attr, Key


class DynamoDBAllocationRepository:
    def __init__(self, table):
        self.table = table

    async def get_by_id(self, allocation_id: str):
        response = await self.table.get_item(
            Key={
                "PK": f"ALLOCATION#{allocation_id}",
                "SK": "PROFILE"
            }
        )

        return response.get("Item")

    async def get_by_engineer_id(self, engineer_id: str):
        items = []

        response = await self.table.query(
            IndexName="GSI1",
            KeyConditionExpression=Key("GSI1PK").eq(
                f"ENGINEER#{engineer_id}"
            )
        )

        items.extend(response.get("Items", []))

        while "LastEvaluatedKey" in response:
            response = await self.table.query(
                IndexName="GSI1",
                KeyConditionExpression=Key("GSI1PK").eq(
                    f"ENGINEER#{engineer_id}"
                ),
                ExclusiveStartKey=response["LastEvaluatedKey"]
            )

            items.extend(response.get("Items", []))

        return items

    async def get_all(self):
        response = await self.table.scan(FilterExpression=Attr("PK").begins_with("ALLOCATION#"))

        return response.get("Items", [])

    async def create(self, allocation_data):
        item = {
            **allocation_data,
            "PK": f"ALLOCATION#{allocation_data['allocation_id']}",
            "SK": "PROFILE",
            "GSI1PK": f"ENGINEER#{allocation_data['engineer_id']}",
            "GSI1SK": (
                f"ALLOCATION#{allocation_data['start_date']}"
                f"#{allocation_data['allocation_id']}"
            ),
            "GSI2PK": f"PROJECT#{allocation_data['project_id']}",
            "GSI2SK": (
                f"ALLOCATION#{allocation_data['start_date']}"
                f"#{allocation_data['allocation_id']}"
            )
        }

        await self.table.put_item(Item=item,ConditionExpression="attribute_not_exists(PK)")

        return item

    async def update(self, allocation_id: str, allocation_data: dict):
        existing = await self.get_by_id(allocation_id)

        if existing is None:
            return None

        updated_data = {
            **existing,
            **allocation_data
        }

        updated_data["GSI1PK"] = (
            f"ENGINEER#{updated_data['engineer_id']}")

        updated_data["GSI1SK"] = (
            f"ALLOCATION#{updated_data['start_date']}"
            f"#{allocation_id}")

        updated_data["GSI2PK"] = (
            f"PROJECT#{updated_data['project_id']}")

        updated_data["GSI2SK"] = (
            f"ALLOCATION#{updated_data['start_date']}"
            f"#{allocation_id}")

        update_expression = "SET "
        expression_values = {}
        expression_names = {}
        updates = []

        for key, value in allocation_data.items():
            attribute_name = f"#{key}"
            attribute_value = f":{key}"

            updates.append(f"{attribute_name} = {attribute_value}")

            expression_names[attribute_name] = key
            expression_values[attribute_value] = value

        for key in ("GSI1PK", "GSI1SK", "GSI2PK", "GSI2SK"):
            attribute_name = f"#{key}"
            attribute_value = f":{key}"

            updates.append(f"{attribute_name} = {attribute_value}")

            expression_names[attribute_name] = key
            expression_values[attribute_value] = updated_data[key]

        update_expression += ", ".join(updates)

        response = await self.table.update_item(
            Key={
                "PK": f"ALLOCATION#{allocation_id}",
                "SK": "PROFILE"
            },
            ConditionExpression=(
                "attribute_exists(PK) AND attribute_exists(SK)"
            ),
            UpdateExpression=update_expression,
            ExpressionAttributeNames=expression_names,
            ExpressionAttributeValues=expression_values,
            ReturnValues="ALL_NEW"
        )

        return response.get("Attributes")

    async def delete(self, allocation_id: str):
        response = await self.table.delete_item(
            Key={
                "PK": f"ALLOCATION#{allocation_id}",
                "SK": "PROFILE"
            },
            ReturnValues="ALL_OLD"
        )

        return response.get("Attributes")
