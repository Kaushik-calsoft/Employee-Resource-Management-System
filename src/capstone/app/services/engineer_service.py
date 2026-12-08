
from datetime import datetime, timezone

from ..core.exceptions import (
    ResourceNotFoundError,
    DuplicateResourceError,
    BusinessRuleError,
)
from ..core.cognito_service import create_engineer_cognito_user


class EmployeeService:
    def __init__(self, repository, audit_repository):
        self.repository = repository
        self.audit_repository = audit_repository

    async def get_employee(self, engineer_id: str):
        return await self.repository.get_by_id(engineer_id)

    async def get_employee_by_cognito_user_id(self, cognito_user_id: str):
        return await self.repository.get_by_cognito_user_id(cognito_user_id)

    async def get_all_employees(self):
        return await self.repository.get_all()

    async def get_employees_by_department(self, department: str):
        return await self.repository.get_by_department(department)

    async def create_employee(self, employee, actor_id: str):
        employee_data = employee.model_dump()

        existing = await self.repository.get_by_id(
            employee_data["engineer_id"]
        )

        if existing:
            raise DuplicateResourceError("Engineer already exists")

        # Create Cognito account and retrieve its unique sub.
        cognito_user_id = create_engineer_cognito_user(
            email=employee_data["email"],
            name=employee_data["name"],
        )

        employee_data["cognito_user_id"] = cognito_user_id

        now = datetime.now(timezone.utc).isoformat()
        employee_data["created_at"] = now
        employee_data["updated_at"] = now

        created_employee = await self.repository.create(employee_data)

        audit_data = {
            "event_id": f"AUD#ENG#{employee_data['engineer_id']}#{now}",
            "entity_type": "Engineer",
            "entity_id": employee_data["engineer_id"],
            "actor_id": actor_id,
            "action": "CREATE",
            "timestamp": now,
            "before": None,
            "after": created_employee,
        }

        await self.audit_repository.create(audit_data)

        return created_employee

    async def update_employee(
        self,
        engineer_id: str,
        employee_data,
        actor_id: str,
    ):
        existing = await self.repository.get_by_id(engineer_id)

        if existing is None:
            raise ResourceNotFoundError("Engineer not found")

        update_data = employee_data.model_dump(exclude_unset=True)

        if not update_data:
            return existing

        now = datetime.now(timezone.utc).isoformat()
        update_data["updated_at"] = now

        updated_employee = await self.repository.update(
            engineer_id,
            update_data,
        )

        audit_data = {
            "event_id": f"AUD#ENG#{engineer_id}#{now}",
            "entity_type": "Engineer",
            "entity_id": engineer_id,
            "actor_id": actor_id,
            "action": "UPDATE",
            "timestamp": now,
            "before": existing,
            "after": updated_employee,
        }

        await self.audit_repository.create(audit_data)

        return updated_employee

    async def delete_employee(self, engineer_id: str, actor_id: str):
        existing = await self.repository.get_by_id(engineer_id)

        if existing is None:
            raise ResourceNotFoundError("Engineer not found")

        deleted_employee = await self.repository.delete(engineer_id)

        now = datetime.now(timezone.utc).isoformat()

        audit_data = {
            "event_id": f"AUD#ENG#{engineer_id}#{now}",
            "entity_type": "Engineer",
            "entity_id": engineer_id,
            "actor_id": actor_id,
            "action": "DELETE",
            "timestamp": now,
            "before": existing,
            "after": None,
        }

        await self.audit_repository.create(audit_data)

        return deleted_employee
