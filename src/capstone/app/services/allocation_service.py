
import asyncio
from datetime import UTC, date, datetime
from typing import ClassVar

from botocore.exceptions import ClientError

from ..core.exceptions import (
    BusinessRuleError,
    DuplicateResourceError,
    ResourceNotFoundError,
)


class AllocationService:
    MAX_TRANSACTION_RETRIES = 3

    # DynamoDB transaction cancellation reasons that are safe
    # to retry after re-reading the latest data.
    RETRYABLE_CANCELLATION_REASONS: ClassVar[set[str]] = {
        "TransactionConflict",
        "ConditionalCheckFailed",
        "ProvisionedThroughputExceeded",
        "ThrottlingError",
    }

    def __init__(
        self,
        allocation_repository,
        project_repository,
        engineer_repository,
        audit_repository,
    ):
        self.allocation_repository = allocation_repository
        self.project_repository = project_repository
        self.engineer_repository = engineer_repository
        self.audit_repository = audit_repository

    # ---------------------------------------------------------
    # READ OPERATIONS
    # ---------------------------------------------------------

    async def get_all(self):
        return await self.allocation_repository.get_all()

    async def get_by_id(self, allocation_id: str):
        return await self.allocation_repository.get_by_id(
            allocation_id
        )

    # ---------------------------------------------------------
    # CONCURRENCY HELPERS
    # ---------------------------------------------------------

    async def _get_engineer_version(self, engineer_id: str):
        """
        Read the Engineer profile using a strongly consistent
        repository read.

        Existing records without allocation_version use version 0.
        """
        engineer = await self.engineer_repository.get_by_id(
            engineer_id
        )

        if engineer is None:
            raise ResourceNotFoundError("Engineer not found")

        version = int(engineer.get("allocation_version", 0))

        return engineer, version

    async def _get_engineer_versions(self, engineer_ids):
        """
        Read versions for all affected Engineers.

        Sorting provides a consistent read order when an
        allocation is moved between Engineers.
        """
        versions = {}
        engineers = {}

        for engineer_id in sorted(set(engineer_ids)):
            engineer, version = await self._get_engineer_version(
                engineer_id
            )

            engineers[engineer_id] = engineer
            versions[engineer_id] = version

        return engineers, versions

    async def _get_consistent_engineer_allocations(
        self,
        engineer_id: str,
    ):
        """
        Read allocations from the Engineer partition using
        a strongly consistent base-table query.
        """
        return (
            await self.allocation_repository
            .get_by_engineer_id_consistent(engineer_id)
        )

    @staticmethod
    def _is_retryable_transaction_error(error: ClientError):
        """
        Identify transaction errors that may be resolved by
        re-reading the latest data and retrying.

        Permanent validation and configuration errors are
        not retried.
        """
        error_code = (
            error.response.get("Error", {}).get("Code")
        )

        # DynamoDB reports this separately from
        # TransactionCanceledException.
        if error_code == "TransactionConflictException":
            return True

        if error_code != "TransactionCanceledException":
            return False

        cancellation_reasons = error.response.get(
            "CancellationReasons",
            [],
        )

        # Without cancellation details, do not assume that
        # the failure was caused by concurrency.
        if not cancellation_reasons:
            return False

        actual_reasons = [
            reason.get("Code")
            for reason in cancellation_reasons
            if reason.get("Code") not in (None, "None")
        ]

        if not actual_reasons:
            return False

        # Retry only when every reported reason is one
        # of the recognized retryable conditions.
        return all(
            reason in AllocationService.RETRYABLE_CANCELLATION_REASONS
            for reason in actual_reasons
        )

    # ---------------------------------------------------------
    # ALLOCATION VALIDATION
    # ---------------------------------------------------------

    async def validate_allocation(
        self,
        allocation_data,
        exclude_id=None,
        engineer=None,
        existing_allocations=None,
    ):
        if engineer is None:
            engineer = await self.engineer_repository.get_by_id(
                allocation_data["engineer_id"]
            )

        if engineer is None:
            raise ResourceNotFoundError("Engineer not found")

        is_active_allocation = (
            allocation_data["status"].lower() == "active"
        )

        if (
            not engineer["active"] 
            and (exclude_id is None or is_active_allocation)
            ):
                raise BusinessRuleError(
                    "Inactive engineer cannot receive or retain "
                    "active allocations"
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
            if existing_allocations is None:
                existing_allocations = (
                    await self._get_consistent_engineer_allocations(
                        allocation_data["engineer_id"]
                    )
                )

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
                        total_percent += existing[
                            "allocation_percent"
                        ]

                if total_percent > 100:
                    raise BusinessRuleError(
                        f"Engineer allocation exceeds 100% "
                        f"on {check_date}"
                    )

    # ---------------------------------------------------------
    # AUDIT HELPER
    # ---------------------------------------------------------

    async def _create_audit_event(
        self,
        allocation_id: str,
        actor_id: str,
        action: str,
        before,
        after,
    ):
        now = datetime.now(UTC).isoformat()

        audit_data = {
            "event_id": f"AUD#ALLOC#{allocation_id}#{now}",
            "entity_type": "Allocation",
            "entity_id": allocation_id,
            "actor_id": actor_id,
            "action": action,
            "timestamp": now,
            "before": before,
            "after": after,
        }

        await self.audit_repository.create(audit_data)

    # ---------------------------------------------------------
    # CREATE ALLOCATION
    # ---------------------------------------------------------

    async def create(self, allocation, actor_id: str):
        allocation_data = allocation.model_dump(
            mode="json"
        )

        for attempt in range(self.MAX_TRANSACTION_RETRIES):
            existing = await self.allocation_repository.get_by_id(
                allocation_data["allocation_id"]
            )

            if existing:
                raise DuplicateResourceError(
                    "Allocation already exists"
                )

            engineer, version = await self._get_engineer_version(
                allocation_data["engineer_id"]
            )

            existing_allocations = (
                await self._get_consistent_engineer_allocations(
                    allocation_data["engineer_id"]
                )
            )

            await self.validate_allocation(
                allocation_data,
                engineer=engineer,
                existing_allocations=existing_allocations,
            )

            try:
                created_allocation = (
                    await self.allocation_repository.create_transactional(
                        allocation_data,
                        engineer_version=version,
                    )
                )

            except ClientError as error:
                if not self._is_retryable_transaction_error(error):
                    raise

                if attempt == self.MAX_TRANSACTION_RETRIES - 1:
                    raise BusinessRuleError(
                        "Allocation changed concurrently. "
                        "Please retry the request."
                    ) from error

                await asyncio.sleep(0.05 * (attempt + 1))
                continue

            # The transaction succeeded. Audit is deliberately
            # outside the retry block.
            await self._create_audit_event(
                allocation_id=allocation_data["allocation_id"],
                actor_id=actor_id,
                action="CREATE",
                before=None,
                after=created_allocation,
            )

            return created_allocation

        raise BusinessRuleError(
            "Unable to create allocation due to concurrent changes"
        )

    # ---------------------------------------------------------
    # UPDATE ALLOCATION
    # ---------------------------------------------------------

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

        if not update_data:
            existing = await self.allocation_repository.get_by_id(
                allocation_id
            )

            if existing is None:
                raise ResourceNotFoundError("Allocation not found")

            return existing

        for attempt in range(self.MAX_TRANSACTION_RETRIES):
            existing = await self.allocation_repository.get_by_id(
                allocation_id
            )

            if existing is None:
                raise ResourceNotFoundError("Allocation not found")

            combined_data = {
                **existing,
                **update_data,
            }

            old_engineer_id = existing["engineer_id"]
            new_engineer_id = combined_data["engineer_id"]

            engineers, expected_versions = (
                await self._get_engineer_versions(
                    [old_engineer_id, new_engineer_id]
                )
            )

            new_engineer = engineers[new_engineer_id]

            existing_allocations = (
                await self._get_consistent_engineer_allocations(
                    new_engineer_id
                )
            )

            await self.validate_allocation(
                combined_data,
                exclude_id=allocation_id,
                engineer=new_engineer,
                existing_allocations=existing_allocations,
            )

            try:
                updated_allocation = (
                    await self.allocation_repository.update_transactional(
                        allocation_id=allocation_id,
                        allocation_data=update_data,
                        expected_versions=expected_versions,
                    )
                )

                if updated_allocation is None:
                    raise ResourceNotFoundError(
                        "Allocation not found"
                    )

            except ClientError as error:
                if not self._is_retryable_transaction_error(error):
                    raise

                if attempt == self.MAX_TRANSACTION_RETRIES - 1:
                    raise BusinessRuleError(
                        "Allocation changed concurrently. "
                        "Please retry the request."
                    ) from error

                await asyncio.sleep(0.05 * (attempt + 1))
                continue

            # Audit only after the transaction succeeds.
            await self._create_audit_event(
                allocation_id=allocation_id,
                actor_id=actor_id,
                action="UPDATE",
                before=existing,
                after=updated_allocation,
            )

            return updated_allocation

        raise BusinessRuleError(
            "Unable to update allocation due to concurrent changes"
        )

    # ---------------------------------------------------------
    # DELETE ALLOCATION
    # ---------------------------------------------------------

    async def delete_allocation(
        self,
        allocation_id: str,
        actor_id: str,
    ):
        for attempt in range(self.MAX_TRANSACTION_RETRIES):
            existing = await self.allocation_repository.get_by_id(
                allocation_id
            )

            if existing is None:
                raise ResourceNotFoundError("Allocation not found")

            _, version = await self._get_engineer_version(
                existing["engineer_id"]
            )

            try:
                deleted_allocation = (
                    await self.allocation_repository.delete_transactional(
                        allocation_id=allocation_id,
                        engineer_version=version,
                    )
                )

                if deleted_allocation is None:
                    raise ResourceNotFoundError(
                        "Allocation not found"
                    )

            except ClientError as error:
                if not self._is_retryable_transaction_error(error):
                    raise

                if attempt == self.MAX_TRANSACTION_RETRIES - 1:
                    raise BusinessRuleError(
                        "Allocation changed concurrently. "
                        "Please retry the request."
                    ) from error

                await asyncio.sleep(0.05 * (attempt + 1))
                continue

            # Audit only after the transaction succeeds.
            await self._create_audit_event(
                allocation_id=allocation_id,
                actor_id=actor_id,
                action="DELETE",
                before=existing,
                after=None,
            )

            return deleted_allocation

        raise BusinessRuleError(
            "Unable to delete allocation due to concurrent changes"
        )
