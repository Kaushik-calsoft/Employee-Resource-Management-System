
from datetime import date, datetime, timezone

from ..core.exceptions import (
    BusinessRuleError,
    ResourceNotFoundError,
    DuplicateResourceError,
)


class ProjectService:
    def __init__(
        self,
        repository,
        audit_repository,
        manager_repository,
    ):
        self.repository = repository
        self.audit_repository = audit_repository
        self.manager_repository = manager_repository

    async def validate_manager(self, manager_id: str):
        if not manager_id:
            raise BusinessRuleError(
                "A valid Manager ID is required"
            )

        manager = await self.manager_repository.get_by_id(
            manager_id
        )

        if manager is None:
            raise BusinessRuleError(
                "The assigned Manager does not exist"
            )

        return manager

    async def create_project(self, project, actor_id: str):
        project_data = project.model_dump()

        existing = await self.repository.get_by_id(
            project_data["project_id"]
        )

        if existing:
            raise DuplicateResourceError(
                "Project already exists"
            )

        await self.validate_manager(
            project_data["manager_id"]
        )

        created_project = await self.repository.create(
            project_data
        )

        now = datetime.now(timezone.utc).isoformat()

        audit_data = {
            "event_id": (
                f"AUD#PROJ#{project_data['project_id']}#{now}"
            ),
            "entity_type": "Project",
            "entity_id": project_data["project_id"],
            "actor_id": actor_id,
            "action": "CREATE",
            "timestamp": now,
            "before": None,
            "after": created_project,
        }

        await self.audit_repository.create(audit_data)

        return created_project

    async def get_all_project(self):
        return await self.repository.get_all()

    async def get_by_id(self, project_id: str):
        return await self.repository.get_by_id(project_id)

    async def update_project(
        self,
        project_id: str,
        project_data,
        actor_id: str,
    ):
        existing = await self.repository.get_by_id(
            project_id
        )

        if existing is None:
            raise ResourceNotFoundError(
                "Project not found"
            )

        updated_data = project_data.model_dump(
            exclude_unset=True
        )

        if not updated_data:
            return existing

        if "manager_id" in updated_data:
            await self.validate_manager(
                updated_data["manager_id"]
            )

        start_date = updated_data.get(
            "start_date",
            existing["start_date"],
        )

        end_date = updated_data.get(
            "end_date",
            existing["end_date"],
        )

        if isinstance(start_date, str):
            start_date = date.fromisoformat(start_date)

        if isinstance(end_date, str):
            end_date = date.fromisoformat(end_date)

        if end_date < start_date:
            raise BusinessRuleError(
                "Project end date cannot be earlier than start date"
            )

        updated_project = await self.repository.update(
            project_id,
            updated_data,
        )

        now = datetime.now(timezone.utc).isoformat()

        audit_data = {
            "event_id": f"AUD#PROJ#{project_id}#{now}",
            "entity_type": "Project",
            "entity_id": project_id,
            "actor_id": actor_id,
            "action": "UPDATE",
            "timestamp": now,
            "before": existing,
            "after": updated_project,
        }

        await self.audit_repository.create(audit_data)

        return updated_project

    async def delete_project(
        self,
        project_id: str,
        actor_id: str,
    ):
        existing = await self.repository.get_by_id(
            project_id
        )

        if existing is None:
            raise ResourceNotFoundError(
                "Project not found"
            )

        deleted_project = await self.repository.delete(
            project_id
        )

        now = datetime.now(timezone.utc).isoformat()

        audit_data = {
            "event_id": f"AUD#PROJ#{project_id}#{now}",
            "entity_type": "Project",
            "entity_id": project_id,
            "actor_id": actor_id,
            "action": "DELETE",
            "timestamp": now,
            "before": existing,
            "after": None,
        }

        await self.audit_repository.create(audit_data)

        return deleted_project
