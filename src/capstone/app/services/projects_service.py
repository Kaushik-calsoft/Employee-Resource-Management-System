
from ..repository.dynamo_projects_repo import DynamoDBProjectRepository
from ..repository.dynamodb_audit_repo import DynamoDBAuditRepository
from datetime import date, datetime, timezone
from ..core.exceptions import (
    BusinessRuleError,
    ResourceNotFoundError,
    DuplicateResourceError
)


class ProjectService:
    def __init__(self, repository, audit_repository):
        self.repository = repository
        self.audit_repository = audit_repository

    async def create_project(self, project):
        project_data = project.model_dump()

        existing = await self.repository.get_by_id(
            project_data["project_id"]
        )

        if existing:
            raise DuplicateResourceError("Project already exists")

        created_project = await self.repository.create(project_data)

        now = datetime.now(timezone.utc).isoformat()

        audit_data = {
            "event_id": f"AUD#PROJ#{project_data['project_id']}#{now}",
            "entity_type": "Project",
            "entity_id": project_data["project_id"],
            "actor_id": "SYSTEM",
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

    async def update_project(self, project_id: str, project_data):
        existing = await self.repository.get_by_id(project_id)

        if existing is None:
            raise ResourceNotFoundError("Project not found")

        updated_data = project_data.model_dump(exclude_unset=True)

        if not updated_data:
            return existing

        start_date = updated_data.get("start_date", existing["start_date"])
        end_date = updated_data.get("end_date", existing["end_date"])

        if isinstance(start_date, str):
            start_date = date.fromisoformat(start_date)

        if isinstance(end_date, str):
            end_date = date.fromisoformat(end_date)

        if end_date < start_date:
            raise BusinessRuleError(
                "Project end date cannot be earlier than start date"
            )

        updated_project = await self.repository.update(
            project_id, updated_data
        )

        now = datetime.now(timezone.utc).isoformat()

        audit_data = {
            "event_id": f"AUD#PROJ#{project_id}#{now}",
            "entity_type": "Project",
            "entity_id": project_id,
            "actor_id": "SYSTEM",
            "action": "UPDATE",
            "timestamp": now,
            "before": existing,
            "after": updated_project,
        }

        await self.audit_repository.create(audit_data)

        return updated_project

    async def delete_project(self, project_id: str):
        existing = await self.repository.get_by_id(project_id)

        if existing is None:
            raise ResourceNotFoundError("Project not found")

        deleted_project = await self.repository.delete(project_id)

        now = datetime.now(timezone.utc).isoformat()

        audit_data = {
            "event_id": f"AUD#PROJ#{project_id}#{now}",
            "entity_type": "Project",
            "entity_id": project_id,
            "actor_id": "SYSTEM",
            "action": "DELETE",
            "timestamp": now,
            "before": existing,
            "after": None,
        }

        await self.audit_repository.create(audit_data)

        return deleted_project
