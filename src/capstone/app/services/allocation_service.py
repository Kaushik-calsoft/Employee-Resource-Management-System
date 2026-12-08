
from datetime import date, datetime, timezone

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
        return await self.allocation_repository.get_by_id(
            allocation_id
        )

    async def validate_allocation(
        self,
        allocation_data,
        exclude_id=None,
    ):
        engineer = await self.engineer_repository.get_by_id(
            allocation_data["engineer_id"]
        )

        if engineer is None:
            raise ResourceNotFoundError("Engineer not found")

        is_active_allocation = (
            allocation_data["status"].lower() == "active"
        )

        if not engineer["active"]:
            if exclude_id is None or is_active_allocation:
                raise BusinessRuleError(
                    "Inactive engineer cannot receive or retain active allocations"
                )

        allocation_percent = allocation_data["allocation_percent"]

        if not 1 <= allocation_percent <= 100:
            raise BusinessRuleError(
                "Allocation percentage must be between 1 and 100"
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

        project_start = date.fromisoformat(
            str(project["start_date"])
        )
        project_end = date.fromisoformat(
            str(project["end_date"])
        )

        if allocation_end < allocation_start:
            raise BusinessRuleError(
                "Allocation end date cannot be earlier than start date"
            )

        if (
            allocation_start < project_start
            or allocation_end > project_end
        ):
            raise BusinessRuleError(
                "Allocation dates must fall within project dates"
            )

        if is_active_allocation:
            # Read existing canonical allocation records.
            existing_allocations = (
                await self.allocation_repository.get_by_engineer_id(
                    allocation_data["engineer_id"]
                )
            )

            # Check every date, including start and end dates.
            for current_date in range(
                (allocation_end - allocation_start).days + 1
            ):
                check_date = date.fromordinal(
                    allocation_start.toordinal() + current_date
                )

                total_percent = allocation_percent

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

    # CREATE ALLOCATION
    async def create(self, allocation, actor_id: str):
        allocation_data = allocation.model_dump(mode="json")

        existing = await self.allocation_repository.get_by_id(
            allocation_data["allocation_id"]
        )

        if existing:
            raise DuplicateResourceError(
                "Allocation already exists"
            )

        await self.validate_allocation(allocation_data)

        created_allocation = (
            await self.allocation_repository.create(
                allocation_data
            )
        )

        now = datetime.now(timezone.utc).isoformat()

        audit_data = {
            "event_id": (
                f"AUD#ALLOC#{allocation_data['allocation_id']}#{now}"
            ),
            "entity_type": "Allocation",
            "entity_id": allocation_data["allocation_id"],
            "actor_id": actor_id,
            "action": "CREATE",
            "timestamp": now,
            "before": None,
            "after": created_allocation,
        }

        await self.audit_repository.create(audit_data)

        return created_allocation

    # UPDATE ALLOCATION
    async def update_allocation(
        self,
        allocation_id: str,
        allocation_data,
        actor_id: str,
    ):
        update_data = allocation_data.model_dump(
            exclude_unset=True,
            mode="json",
        )

        existing = await self.allocation_repository.get_by_id(
            allocation_id
        )

        if existing is None:
            raise ResourceNotFoundError("Allocation not found")

        if not update_data:
            return existing

        combined_data = {
            **existing,
            **update_data,
        }

        await self.validate_allocation(
            combined_data,
            exclude_id=allocation_id,
        )

        updated_allocation = (
            await self.allocation_repository.update(
                allocation_id,
                update_data,
            )
        )

        if updated_allocation is None:
            raise ResourceNotFoundError("Allocation not found")

        now = datetime.now(timezone.utc).isoformat()

        audit_data = {
            "event_id": f"AUD#ALLOC#{allocation_id}#{now}",
            "entity_type": "Allocation",
            "entity_id": allocation_id,
            "actor_id": actor_id,
            "action": "UPDATE",
            "timestamp": now,
            "before": existing,
            "after": updated_allocation,
        }

        await self.audit_repository.create(audit_data)

        return updated_allocation

    # DELETE ALLOCATION
    async def delete_allocation(
        self,
        allocation_id: str,
        actor_id: str,
    ):
        existing = await self.allocation_repository.get_by_id(
            allocation_id
        )

        if existing is None:
            raise ResourceNotFoundError("Allocation not found")

        deleted_allocation = (
            await self.allocation_repository.delete(
                allocation_id
            )
        )

        if deleted_allocation is None:
            raise ResourceNotFoundError("Allocation not found")

        now = datetime.now(timezone.utc).isoformat()

        audit_data = {
            "event_id": f"AUD#ALLOC#{allocation_id}#{now}",
            "entity_type": "Allocation",
            "entity_id": allocation_id,
            "actor_id": actor_id,
            "action": "DELETE",
            "timestamp": now,
            "before": existing,
            "after": None,
        }

        await self.audit_repository.create(audit_data)

        return deleted_allocation
