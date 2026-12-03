from datetime import datetime,timezone
from ..repository.dynamodb_audit_repo import DynamoDBAuditRepository
from ..core.exceptions import DuplicateResourceError
import json


class AuditService:
    def __init__(self, repository: DynamoDBAuditRepository):
        self.repository = repository

    async def get_by_id(self, event_id: str):
        return await self.repository.get_by_id(event_id)

    async def get_all(self):
        return await self.repository.get_all()

    
    async def create(self, audit_data):
        item = {
            key: value
            for key, value in audit_data.items()
            if key not in ("before", "after")
        }

        before = audit_data.get("before")
        after = audit_data.get("after")

        item["before_summary"] = (
            json.dumps(before, default=str) if before is not None else None
        )
        item["after_summary"] = (
            json.dumps(after, default=str) if after is not None else None
        )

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
