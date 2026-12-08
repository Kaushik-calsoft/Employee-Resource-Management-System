
from datetime import datetime, timezone

from ..core.exceptions import (
    BusinessRuleError,
    DuplicateResourceError,
)
from ..core.cognito_service import get_project_manager_by_email


class ManagerService:
    def __init__(self, repository, audit_repository):
        self.repository = repository
        self.audit_repository = audit_repository

    async def create_manager(self, manager, actor_id: str):
        manager_data = manager.model_dump()

        # Check whether Manager ID already exists
        existing = await self.repository.get_by_id(
            manager_data["manager_id"]
        )

        if existing:
            raise DuplicateResourceError(
                "Manager already exists"
            )

        # Find Cognito user and verify ProjectManager group
        try:
            cognito_user_id = get_project_manager_by_email(
                manager_data["manager_email"]
            )
        except ValueError as error:
            raise BusinessRuleError(str(error)) from error

        # Check whether Cognito user is already linked
        existing_manager = await self.repository.get_by_cognito_user_id(
            cognito_user_id
        )

        if existing_manager:
            raise DuplicateResourceError(
                "This Cognito user is already registered as a Manager"
            )

        # Prepare Manager DynamoDB record
        manager_record = {
            "manager_id": manager_data["manager_id"],
            "name": manager_data["name"],
            "cognito_user_id": cognito_user_id,
        }

        created_manager = await self.repository.create(
            manager_record
        )

        # Create audit event
        now = datetime.now(timezone.utc).isoformat()

        audit_data = {
            "event_id": f"AUD#MGR#{manager_data['manager_id']}#{now}",
            "entity_type": "Manager",
            "entity_id": manager_data["manager_id"],
            "actor_id": actor_id,
            "action": "CREATE",
            "timestamp": now,
            "before": None,
            "after": created_manager,
        }

        await self.audit_repository.create(audit_data)

        return created_manager

    async def get_by_id(self, manager_id: str):
        return await self.repository.get_by_id(manager_id)
