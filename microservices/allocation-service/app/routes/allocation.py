
import logging

import httpx
from fastapi import APIRouter, Depends, HTTPException

from app.dependencies import (
    get_allocation_table,
    get_current_user,
    get_engineer_http_client,
    get_manager_http_client,
    get_project_http_client,
    require_admin_or_project_manager,
)
from app.models import (
    AllocationCreate,
    AllocationResponse,
    AllocationUpdate,
)
from app.services.allocation_service import (
    create_allocation,
    delete_allocation,
    get_allocation,
    get_allocations_by_engineer,
    get_allocations_by_project,
    update_allocation,
)
from app.services.audit_publisher import (
    publish_allocation_audit_event,
)
from app.services.engineer_client import (
    EngineerInactiveError,
    EngineerNotFoundError,
    EngineerServiceError,
    EngineerServiceTimeoutError,
    EngineerServiceUnavailableError,
    get_engineer_by_cognito_sub,
    validate_engineer,
)
from app.services.manager_client import (
    ManagerServiceError,
    ManagerServiceTimeoutError,
    ManagerServiceUnavailableError,
    get_manager_by_cognito_sub,
)
from app.services.project_client import (
    ProjectServiceError,
    ProjectServiceTimeoutError,
    ProjectServiceUnavailableError,
    get_project_by_id,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/allocations", tags=["Allocations"])


def publish_allocation_audit_safely(
    action: str,
    allocation_id: str,
    current_user: dict,
    before: dict | None = None,
    after: dict | None = None,
):
    """
    Publish audit events without interrupting business operations
    if the SQS queue is temporarily unavailable.
    """
    try:
        publish_allocation_audit_event(
            action=action,
            allocation_id=allocation_id,
            current_user=current_user,
            before=before,
            after=after,
        )
    except Exception:
        logger.exception(
            "Failed to publish Allocation audit event. "
            "action=%s allocation_id=%s",
            action,
            allocation_id,
        )


def handle_project_service_error(error: ProjectServiceError) -> HTTPException:
    if isinstance(error, ProjectServiceTimeoutError):
        return HTTPException(status_code=504, detail=str(error))

    if isinstance(error, ProjectServiceUnavailableError):
        return HTTPException(status_code=503, detail=str(error))

    return HTTPException(status_code=502, detail=str(error))


def handle_manager_service_error(error: ManagerServiceError) -> HTTPException:
    if isinstance(error, ManagerServiceTimeoutError):
        return HTTPException(status_code=504, detail=str(error))

    if isinstance(error, ManagerServiceUnavailableError):
        return HTTPException(status_code=503, detail=str(error))

    return HTTPException(status_code=502, detail=str(error))


def handle_engineer_service_error(error: EngineerServiceError) -> HTTPException:
    if isinstance(error, EngineerNotFoundError):
        return HTTPException(status_code=404, detail=str(error))

    if isinstance(error, EngineerInactiveError):
        return HTTPException(status_code=409, detail=str(error))

    if isinstance(error, EngineerServiceTimeoutError):
        return HTTPException(status_code=504, detail=str(error))

    if isinstance(error, EngineerServiceUnavailableError):
        return HTTPException(status_code=503, detail=str(error))

    return HTTPException(status_code=502, detail=str(error))


def get_authenticated_manager(current_user, manager_http_client):
    try:
        manager = get_manager_by_cognito_sub(
            manager_http_client,
            current_user["sub"],
        )
    except ManagerServiceError as error:
        raise handle_manager_service_error(error) from error

    if manager is None:
        raise HTTPException(
            status_code=403,
            detail="Manager record not found.",
        )

    return manager


def verify_project_manager_ownership(
    project_id,
    current_user,
    project_http_client,
    manager_http_client,
):
    try:
        project = get_project_by_id(
            project_http_client,
            project_id,
        )
    except ProjectServiceError as error:
        raise handle_project_service_error(error) from error

    if project is None:
        raise HTTPException(
            status_code=404,
            detail="Project not found.",
        )

    manager = get_authenticated_manager(
        current_user,
        manager_http_client,
    )

    if manager.get("manager_id") != project.get("manager_id"):
        raise HTTPException(
            status_code=403,
            detail="You are not authorized to access this project's allocations.",
        )

    return project


def get_authenticated_engineer(current_user, engineer_http_client):
    try:
        return get_engineer_by_cognito_sub(
            engineer_http_client,
            current_user["sub"],
        )
    except EngineerServiceError as error:
        raise handle_engineer_service_error(error) from error


@router.post(
    "",
    response_model=AllocationResponse,
    status_code=201,
)
def create_new_allocation(
    allocation: AllocationCreate,
    current_user=Depends(require_admin_or_project_manager),
    table=Depends(get_allocation_table),
    project_http_client: httpx.Client = Depends(get_project_http_client),
    manager_http_client: httpx.Client = Depends(get_manager_http_client),
    engineer_http_client: httpx.Client = Depends(get_engineer_http_client),
):
    try:
        project = get_project_by_id(
            project_http_client,
            allocation.project_id,
        )

        if project is None:
            raise HTTPException(
                status_code=404,
                detail="Project not found.",
            )

    except ProjectServiceError as error:
        raise handle_project_service_error(error) from error

    if "Admin" not in current_user["groups"]:
        manager = get_authenticated_manager(
            current_user,
            manager_http_client,
        )

        if manager.get("manager_id") != project.get("manager_id"):
            raise HTTPException(
                status_code=403,
                detail="You are not authorized to allocate resources to this project.",
            )

    try:
        validate_engineer(
            engineer_http_client,
            allocation.engineer_id,
        )
    except EngineerServiceError as error:
        raise handle_engineer_service_error(error) from error

    created_allocation = create_allocation(
        allocation,
        table,
    )

    publish_allocation_audit_safely(
        action="CREATE",
        allocation_id=created_allocation["allocation_id"],
        current_user=current_user,
        after=created_allocation,
    )

    return created_allocation


@router.get(
    "/{allocation_id}",
    response_model=AllocationResponse,
)
def get_allocation_by_id(
    allocation_id: str,
    current_user=Depends(get_current_user),
    table=Depends(get_allocation_table),
    project_http_client: httpx.Client = Depends(get_project_http_client),
    manager_http_client: httpx.Client = Depends(get_manager_http_client),
    engineer_http_client: httpx.Client = Depends(get_engineer_http_client),
):
    allocation = get_allocation(allocation_id, table)
    groups = current_user["groups"]

    if "Admin" in groups:
        return allocation

    if "ProjectManager" in groups:
        verify_project_manager_ownership(
            allocation["project_id"],
            current_user,
            project_http_client,
            manager_http_client,
        )
        return allocation

    if "Engineer" in groups:
        engineer = get_authenticated_engineer(
            current_user,
            engineer_http_client,
        )

        if engineer.get("engineer_id") != allocation.get("engineer_id"):
            raise HTTPException(
                status_code=403,
                detail="You are not authorized to access this allocation.",
            )

        return allocation

    raise HTTPException(
        status_code=403,
        detail="You are not authorized to access allocations.",
    )


@router.get(
    "/engineer/{engineer_id}",
    response_model=list[AllocationResponse],
)
def get_engineer_allocations(
    engineer_id: str,
    current_user=Depends(get_current_user),
    table=Depends(get_allocation_table),
    engineer_http_client: httpx.Client = Depends(get_engineer_http_client),
):
    groups = current_user["groups"]

    if "Admin" not in groups:
        if "Engineer" not in groups:
            raise HTTPException(
                status_code=403,
                detail="Only Admins or Engineers can access this endpoint.",
            )

        engineer = get_authenticated_engineer(
            current_user,
            engineer_http_client,
        )

        if engineer.get("engineer_id") != engineer_id:
            raise HTTPException(
                status_code=403,
                detail="You can only access your own allocations.",
            )

    return get_allocations_by_engineer(
        engineer_id,
        table,
    )


@router.get(
    "/project/{project_id}",
    response_model=list[AllocationResponse],
)
def get_project_allocations(
    project_id: str,
    current_user=Depends(get_current_user),
    table=Depends(get_allocation_table),
    project_http_client: httpx.Client = Depends(get_project_http_client),
    manager_http_client: httpx.Client = Depends(get_manager_http_client),
):
    groups = current_user["groups"]

    if "Admin" not in groups:
        if "ProjectManager" not in groups:
            raise HTTPException(
                status_code=403,
                detail="Only Admins or Project Managers can access this endpoint.",
            )

        verify_project_manager_ownership(
            project_id,
            current_user,
            project_http_client,
            manager_http_client,
        )

    return get_allocations_by_project(
        project_id,
        table,
    )


@router.put(
    "/{allocation_id}",
    response_model=AllocationResponse,
)
def update_existing_allocation(
    allocation_id: str,
    allocation: AllocationUpdate,
    current_user=Depends(require_admin_or_project_manager),
    table=Depends(get_allocation_table),
    project_http_client: httpx.Client = Depends(get_project_http_client),
    manager_http_client: httpx.Client = Depends(get_manager_http_client),
    engineer_http_client: httpx.Client = Depends(get_engineer_http_client),
):
    existing_allocation = get_allocation(
        allocation_id,
        table,
    )

    is_admin = "Admin" in current_user["groups"]

    if not is_admin:
        verify_project_manager_ownership(
            existing_allocation["project_id"],
            current_user,
            project_http_client,
            manager_http_client,
        )

    if allocation.project_id is not None:
        try:
            target_project = get_project_by_id(
                project_http_client,
                allocation.project_id,
            )
        except ProjectServiceError as error:
            raise handle_project_service_error(error) from error

        if target_project is None:
            raise HTTPException(
                status_code=404,
                detail="Target project not found.",
            )

        if not is_admin:
            manager = get_authenticated_manager(
                current_user,
                manager_http_client,
            )

            if target_project.get("manager_id") != manager.get("manager_id"):
                raise HTTPException(
                    status_code=403,
                    detail=(
                        "You cannot move an allocation to another manager's project."
                    ),
                )

    if allocation.engineer_id is not None:
        try:
            validate_engineer(
                engineer_http_client,
                allocation.engineer_id,
            )
        except EngineerServiceError as error:
            raise handle_engineer_service_error(error) from error

    updated_allocation = update_allocation(
        allocation_id,
        allocation,
        table,
    )

    publish_allocation_audit_safely(
        action="UPDATE",
        allocation_id=allocation_id,
        current_user=current_user,
        before=existing_allocation,
        after=updated_allocation,
    )

    return updated_allocation


@router.delete(
    "/{allocation_id}",
    response_model=AllocationResponse,
)
def delete_existing_allocation(
    allocation_id: str,
    current_user=Depends(require_admin_or_project_manager),
    table=Depends(get_allocation_table),
    project_http_client: httpx.Client = Depends(get_project_http_client),
    manager_http_client: httpx.Client = Depends(get_manager_http_client),
):
    existing_allocation = get_allocation(
        allocation_id,
        table,
    )

    is_admin = "Admin" in current_user["groups"]

    if not is_admin:
        verify_project_manager_ownership(
            existing_allocation["project_id"],
            current_user,
            project_http_client,
            manager_http_client,
        )

    deleted_allocation = delete_allocation(
        allocation_id,
        table,
    )

    publish_allocation_audit_safely(
        action="DELETE",
        allocation_id=allocation_id,
        current_user=current_user,
        before=deleted_allocation,
    )

    return deleted_allocation
