
from datetime import datetime, timezone

from botocore.exceptions import ClientError

from ..core.exceptions import (
    BusinessRuleError,
    DuplicateResourceError,
    ResourceNotFoundError,
)
from ..core.cognito_service import (
    create_manager_cognito_user,
    delete_cognito_user,
)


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

        # Create Cognito user and assign ProjectManager group
        try:
            cognito_user_id = create_manager_cognito_user(
                email=manager_data["manager_email"],
                name=manager_data["name"],
            )

        except ValueError as error:
            raise BusinessRuleError(str(error)) from error

        except ClientError as error:
            raise BusinessRuleError(
                "Unable to create Manager Cognito user."
            ) from error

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
            "event_id": (
                f"AUD#MGR#{manager_data['manager_id']}#{now}"
            ),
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

    async def delete_manager(
        self,
        manager_id: str,
        actor_id: str,
    ):
        # Retrieve Manager before deletion
        manager = await self.repository.get_by_id(manager_id)

        if not manager:
            raise ResourceNotFoundError(
                "Manager not found"
            )

        cognito_user_id = manager.get("cognito_user_id")

        if not cognito_user_id:
            raise BusinessRuleError(
                "Manager does not have a linked Cognito user"
            )

        # Delete corresponding Cognito account first
        try:
            delete_cognito_user(cognito_user_id)

        except (ValueError, ClientError) as error:
            raise BusinessRuleError(
                "Unable to delete the Manager Cognito account. "
                "Manager record was not deleted."
            ) from error

        # Delete Manager record from DynamoDB
        deleted_manager = await self.repository.delete(manager_id)

        if not deleted_manager:
            raise BusinessRuleError(
                "Cognito account was deleted, but Manager "
                "record deletion from DynamoDB failed."
            )

        # Create audit event
        now = datetime.now(timezone.utc).isoformat()

        audit_data = {
            "event_id": (
                f"AUD#MGR#DELETE#{manager_id}#{now}"
            ),
            "entity_type": "Manager",
            "entity_id": manager_id,
            "actor_id": actor_id,
            "action": "DELETE",
            "timestamp": now,
            "before": deleted_manager,
            "after": None,
        }

        await self.audit_repository.create(audit_data)

        return {
            "message": "Manager and Cognito account deleted successfully",
            "manager_id": manager_id,
        }
