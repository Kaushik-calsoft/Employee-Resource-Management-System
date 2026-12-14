
from boto3.dynamodb.conditions import Key


class DynamoDBManagerRepository:
    def __init__(self, table):
        self.table = table

    async def get_by_id(self, manager_id: str):
        response = await self.table.get_item(
            Key={
                "PK": f"MANAGER#{manager_id}",
                "SK": "PROFILE",
            }
        )

        return response.get("Item")

    async def get_by_cognito_user_id(
        self,
        cognito_user_id: str,
    ):
        response = await self.table.query(
            IndexName="GSI1",
            KeyConditionExpression=(
                Key("GSI1PK").eq(
                    f"COGNITO#{cognito_user_id}"
                )
                & Key("GSI1SK").eq("MANAGER")
            ),
        )

        items = response.get("Items", [])

        return items[0] if items else None

    async def create(self, manager_data: dict):
        item = {
            **manager_data,
            "PK": f"MANAGER#{manager_data['manager_id']}",
            "SK": "PROFILE",
            "GSI1PK": (
                f"COGNITO#{manager_data['cognito_user_id']}"
            ),
            "GSI1SK": "MANAGER",
        }

        await self.table.put_item(
            Item=item,
            ConditionExpression=(
                "attribute_not_exists(PK) "
                "AND attribute_not_exists(SK)"
            ),
        )

        return item

    async def delete(self, manager_id: str):
        response = await self.table.delete_item(
            Key={
                "PK": f"MANAGER#{manager_id}",
                "SK": "PROFILE",
            },
            ReturnValues="ALL_OLD",
        )

        return response.get("Attributes")
