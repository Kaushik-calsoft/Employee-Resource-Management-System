from boto3.dynamodb.conditions import Attr

class DynamoDBEngineerRepository:
    def __init__(self, table):
        self.table = table

    async def get_by_id(self, engineer_id: str):
        response = await self.table.get_item(
            Key={
                "PK": f"ENGINEER#{engineer_id}",
                "SK": "PROFILE"
            }
        )

        return response.get("Item")

    async def get_all(self):
        response = await self.table.scan(
            FilterExpression=Attr("PK").begins_with("ENGINEER#")
        )

        return response.get("Items", [])
    
    async def create(self, engineer_data):
        item = {
            "PK": f"ENGINEER#{engineer_data['engineer_id']}",
            "SK": "PROFILE",
            "GSI1PK": f"EMP#{engineer_data['employee_number']}",
            "GSI1SK": "ENGINEER",
            **engineer_data
        }

        await self.table.put_item(Item=item)

        return item

    async def update(self, engineer_id: str, engineer_data: dict):
        update_expression = "SET "
        expression_values = {}
        expression_names = {}

        updates = []

        for key, value in engineer_data.items():
            attribute_name = f"#{key}"
            attribute_value = f":{key}"

            updates.append(f"{attribute_name} = {attribute_value}")
            expression_names[attribute_name] = key
            expression_values[attribute_value] = value

        update_expression += ", ".join(updates)

        response = await self.table.update_item(
            Key={
                "PK": f"ENGINEER#{engineer_id}",
                "SK": "PROFILE"
            },
            ConditionExpression="attribute_exists(PK) AND attribute_exists(SK)",
            UpdateExpression=update_expression,
            ExpressionAttributeNames=expression_names,
            ExpressionAttributeValues=expression_values,
            ReturnValues="ALL_NEW"
        )

        return response.get("Attributes")

    async def delete(self, engineer_id: str):
        response = await self.table.delete_item(
            Key={
                "PK": f"ENGINEER#{engineer_id}",
                "SK": "PROFILE"
            },
            ReturnValues="ALL_OLD"
        )

        return response.get("Attributes")

    