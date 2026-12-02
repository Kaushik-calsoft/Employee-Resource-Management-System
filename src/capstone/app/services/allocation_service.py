
from datetime import date, datetime, timezone

from ..repository.dynamodb_allocation_repo import DynamoDBAllocationRepository
from ..repository.dynamodb_engineer_repo import DynamoDBEngineerRepository
from ..repository.dynamo_projects_repo import DynamoDBProjectRepository
from ..repository.dynamodb_audit_repo import DynamoDBAuditRepository

from ..core.exceptions import (
    BusinessRuleError,
    ResourceNotFoundError,
    DuplicateResourceError,
)


class AllocationService:
    def __init__(
        self,
        allocation_repository,
        engineer_repository,
        project_repository,
        audit_repository,
    ):
        self.allocation_repository = allocation_repository
        self.project_repository = project_repository
        self.engineer_repository = engineer_repository
        self.audit_repository = audit_repository

    async def get_all(self):
        return await self.allocation_repository.get_all()

    async def get_by_id(self, allocation_id: str):
        return await self.allocation_repository.get_by_id(allocation_id)

    async def validate_allocation(self, allocation_data, exclude_id=None):

        engineer = await self.engineer_repository.get_by_id(
            allocation_data["engineer_id"]
        )

        if engineer is None:
            raise ResourceNotFoundError("Engineer not found")

        if not engineer["active"]:
            raise BusinessRuleError(
                "Inactive engineer cannot receive allocations"
            )

        project = await self.project_repository.get_by_id(
            allocation_data["project_id"]
        )

        if project is None:
            raise ResourceNotFoundError("Project not found")

        allocation_start = date.fromisoformat(
            str(allocation_data["start_date"])
        )
        allocation_end = date.fromisoformat(
            str(allocation_data["end_date"])
        )
        project_start = date.fromisoformat(str(project["start_date"]))
        project_end = date.fromisoformat(str(project["end_date"]))

        if allocation_start < project_start or allocation_end > project_end:
            raise BusinessRuleError(
                "Allocation dates must fall within project dates"
            )

        if allocation_data["status"].lower() == "active":

            existing_allocations = (
                await self.allocation_repository.get_by_engineer_id(
                    allocation_data["engineer_id"]
                )
            )

            for current_date in range(
                (allocation_end - allocation_start).days + 1
            ):
                check_date = date.fromordinal(
                    allocation_start.toordinal() + current_date
                )

                total_percent = allocation_data["allocation_percent"]

                for existing in existing_allocations:

                    if existing["allocation_id"] == exclude_id:
                        continue

                    if existing["status"].lower() != "active":
                        continue

                    existing_start = date.fromisoformat(
                        str(existing["start_date"])
                    )
                    existing_end = date.fromisoformat(
                        str(existing["end_date"])
                    )

                    if existing_start <= check_date <= existing_end:
                        total_percent += existing["allocation_percent"]

                if total_percent > 100:
                    raise BusinessRuleError(
                        f"Engineer allocation exceeds 100% on {check_date}"
                    )

    async def create(self, allocation):
        allocation_data = allocation.model_dump(mode="json")

        existing = await self.allocation_repository.get_by_id(
            allocation_data["allocation_id"]
        )

        if existing:
            raise DuplicateResourceError("Allocation already exists")

        await self.validate_allocation(allocation_data)

        created_allocation = await self.allocation_repository.create(
            allocation_data
        )

        now = datetime.now(timezone.utc).isoformat()

        audit_data = {
            "event_id": f"AUD#ALLOC#{allocation_data['allocation_id']}#{now}",
            "entity_type": "Allocation",
            "entity_id": allocation_data["allocation_id"],
            "actor_id": "SYSTEM",
            "action": "CREATE",
            "timestamp": now,
            "before": None,
            "after": created_allocation,
        }

        await self.audit_repository.create(audit_data)

        return created_allocation

    async def update_allocation(self, allocation_id: str, allocation_data):
        existing = await self.allocation_repository.get_by_id(
            allocation_id
        )

        if existing is None:
            raise ResourceNotFoundError("Allocation not found")

        update_data = allocation_data.model_dump(
            exclude_unset=True,
            mode="json",
        )

        if not update_data:
            return existing

        combined_data = {**existing, **update_data}

        await self.validate_allocation(
            combined_data,
            exclude_id=allocation_id,
        )

        updated_allocation = await self.allocation_repository.update(
            allocation_id,
            update_data,
        )

        now = datetime.now(timezone.utc).isoformat()

        audit_data = {
            "event_id": f"AUD#ALLOC#{allocation_id}#{now}",
            "entity_type": "Allocation",
            "entity_id": allocation_id,
            "actor_id": "SYSTEM",
            "action": "UPDATE",
            "timestamp": now,
            "before": existing,
            "after": updated_allocation,
        }

        await self.audit_repository.create(audit_data)

        return updated_allocation

    async def delete_allocation(self, allocation_id: str):
        existing = await self.allocation_repository.get_by_id(
            allocation_id
        )

        if existing is None:
            raise ResourceNotFoundError("Allocation not found")

        deleted_allocation = await self.allocation_repository.delete(
            allocation_id
        )

        now = datetime.now(timezone.utc).isoformat()

        audit_data = {
            "event_id": f"AUD#ALLOC#{allocation_id}#{now}",
            "entity_type": "Allocation",
            "entity_id": allocation_id,
            "actor_id": "SYSTEM",
            "action": "DELETE",
            "timestamp": now,
            "before": existing,
            "after": None,
        }

        await self.audit_repository.create(audit_data)

        return deleted_allocation
