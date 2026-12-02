from datetime import datetime,timezone
from ..repository.dynamodb_audit_repo import DynamoDBAuditRepository
from ..core.exceptions import DuplicateResourceError


class AuditService:
    def __init__(self, repository: DynamoDBAuditRepository):
        self.repository = repository

    async def get_by_id(self, event_id: str):
        return await self.repository.get_by_id(event_id)

    async def get_all(self):
        return await self.repository.get_all()

    async def create(self, audit):
        audit_data = audit.model_dump(mode = "json")

        existing = await self.repository.get_by_id(
            audit_data["event_id"]
        )

        if existing:
            raise DuplicateResourceError("Audit event already exists")

        audit_data["timestamp"] = datetime.now(timezone.utc).isoformat()

        return await self.repository.create(audit_data)
