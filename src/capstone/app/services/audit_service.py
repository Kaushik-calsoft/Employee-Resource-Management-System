
class AuditService:
    def __init__(self, repository):
        self.repository = repository

    async def get_by_id(self, event_id: str):
        return await self.repository.get_by_id(event_id)

    async def get_all(self):
        return await self.repository.get_all()

    async def create(self, audit_data: dict):
        return await self.repository.create(audit_data)
