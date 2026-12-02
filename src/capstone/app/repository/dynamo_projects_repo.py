
from boto3.dynamodb.conditions import Attr


class DynamoDBProjectRepository:
    def __init__(self, table):
        self.table = table

    async def get_by_id(self, project_id: str):
        response = await self.table.get_item(
            Key={
                "PK": f"PROJECT#{project_id}",
                "SK": "PROFILE"
            }
        )

        return response.get("Item")

    async def get_all(self):
        response = await self.table.scan(
            FilterExpression=Attr("PK").begins_with("PROJECT#")
        )

        return response.get("Items", [])

    async def create(self, project_data: dict):

        if hasattr(project_data["start_date"], "isoformat"):
            project_data["start_date"] = project_data["start_date"].isoformat()

        if hasattr(project_data["end_date"], "isoformat"):
            project_data["end_date"] = project_data["end_date"].isoformat()

        item = {
            **project_data,
            "PK": f"PROJECT#{project_data['project_id']}",
            "SK": "PROFILE",
            "GSI3PK": f"MANAGER#{project_data['manager_user_id']}",
            "GSI3SK": f"PROJECT#{project_data['project_id']}",
        }

        await self.table.put_item(Item=item)

        return item

    async def update(self, project_id: str, project_data: dict):

        if hasattr(project_data.get("start_date"), "isoformat"):
            project_data["start_date"] = project_data["start_date"].isoformat()

        if hasattr(project_data.get("end_date"), "isoformat"):
            project_data["end_date"] = project_data["end_date"].isoformat()

        if "manager_user_id" in project_data:
            project_data["GSI3PK"] = (
                f"MANAGER#{project_data['manager_user_id']}"
            )
            project_data["GSI3SK"] = f"PROJECT#{project_id}"

        update_expression = "SET "
        expression_values = {}
        expression_names = {}
        updates = []

        for key, value in project_data.items():
            attribute_name = f"#{key}"
            attribute_value = f":{key}"

            updates.append(f"{attribute_name} = {attribute_value}")
            expression_names[attribute_name] = key
            expression_values[attribute_value] = value

        update_expression += ", ".join(updates)

        response = await self.table.update_item(
            Key={
                "PK": f"PROJECT#{project_id}",
                "SK": "PROFILE"
            },
            ConditionExpression="attribute_exists(PK) AND attribute_exists(SK)",
            UpdateExpression=update_expression,
            ExpressionAttributeNames=expression_names,
            ExpressionAttributeValues=expression_values,
            ReturnValues="ALL_NEW"
        )

        return response.get("Attributes")

    async def delete(self, project_id: str):
        response = await self.table.delete_item(
            Key={
                "PK": f"PROJECT#{project_id}",
                "SK": "PROFILE"
            },
            ReturnValues="ALL_OLD"
        )

        return response.get("Attributes")
