
from ..repository.dynamodb_engineer_repo import DynamoDBEngineerRepository
from ..repository.dynamodb_audit_repo import DynamoDBAuditRepository
from ..core.exceptions import ResourceNotFoundError, DuplicateResourceError
from datetime import datetime, timezone


class EmployeeService:
    def __init__(self, repository, audit_repository):
        self.repository = repository
        self.audit_repository = audit_repository

    async def get_employee(self, engineer_id: str):
        return await self.repository.get_by_id(engineer_id)

    async def get_all_employees(self):
        return await self.repository.get_all()

    async def create_employee(self, employee):
        employee_data = employee.model_dump()

        existing = await self.repository.get_by_id(
            employee_data["engineer_id"]
        )

        if existing:
            raise DuplicateResourceError("Engineer already exists")

        now = datetime.now(timezone.utc).isoformat()

        employee_data["created_at"] = now
        employee_data["updated_at"] = now

        created_employee = await self.repository.create(employee_data)

        audit_data = {
            "event_id": f"AUD#ENG#{employee_data['engineer_id']}#{now}",
            "entity_type": "Engineer",
            "entity_id": employee_data["engineer_id"],
            "actor_id": "SYSTEM",
            "action": "CREATE",
            "timestamp": now,
            "before": None,
            "after": employee_data,
        }

        await self.audit_repository.create(audit_data)

        return created_employee

    async def update_employee(self, engineer_id: str, employee_data):
        existing = await self.repository.get_by_id(engineer_id)

        if existing is None:
            raise ResourceNotFoundError("Engineer not found")

        update_data = employee_data.model_dump(exclude_unset=True)

        if not update_data:
            return existing

        now = datetime.now(timezone.utc).isoformat()
        update_data["updated_at"] = now

        updated_employee = await self.repository.update(
            engineer_id, update_data
        )

        audit_data = {
            "event_id": f"AUD#ENG#{engineer_id}#{now}",
            "entity_type": "Engineer",
            "entity_id": engineer_id,
            "actor_id": "SYSTEM",
            "action": "UPDATE",
            "timestamp": now,
            "before": existing,
            "after": updated_employee,
        }

        await self.audit_repository.create(audit_data)

        return updated_employee

    async def delete_employee(self, engineer_id: str):
        existing = await self.repository.get_by_id(engineer_id)

        if existing is None:
            raise ResourceNotFoundError("Engineer not found")

        deleted_employee = await self.repository.delete(engineer_id)

        now = datetime.now(timezone.utc).isoformat()

        audit_data = {
            "event_id": f"AUD#ENG#{engineer_id}#{now}",
            "entity_type": "Engineer",
            "entity_id": engineer_id,
            "actor_id": "SYSTEM",
            "action": "DELETE",
            "timestamp": now,
            "before": existing,
            "after": None,
        }

        await self.audit_repository.create(audit_data)

        return deleted_employee
