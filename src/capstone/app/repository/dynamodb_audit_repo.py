from boto3.dynamodb.conditions import Attr


class DynamoDBAuditRepository:
    def __init__(self, table):
        self.table = table

    async def get_by_id(self, event_id: str):
        response = await self.table.scan(
            FilterExpression=Attr("event_id").eq(event_id)
        )

        items = response.get("Items", [])

        return items[0] if items else None

    async def get_all(self):
        response = await self.table.scan(
            FilterExpression=(
                Attr("PK").begins_with("ENTITY#")
                & Attr("SK").begins_with("EVENT#")
            )
        )

        return response.get("Items", [])

    
    
    async def create(self, audit_data):
        item = {
            key: value
            for key, value in audit_data.items()
            if key not in ("before", "after")
        }

        item["before_summary"] = audit_data.get("before")
        item["after_summary"] = audit_data.get("after")

        item["PK"] = (
            f"ENTITY#{audit_data['entity_type']}"
            f"#{audit_data['entity_id']}"
        )

        item["SK"] = (
            f"EVENT#{audit_data['timestamp']}"
            f"#{audit_data['event_id']}"
        )

        await self.table.put_item(
            Item=item,
            ConditionExpression=(
                "attribute_not_exists(PK) "
                "AND attribute_not_exists(SK)"
            ),
        )

        return item
