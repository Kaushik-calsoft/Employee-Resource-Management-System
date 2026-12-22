
import logging

import httpx
from botocore.exceptions import ClientError
from fastapi import APIRouter, Depends, HTTPException, status

from app.dependencies import (
    get_current_user,
    get_manager_http_client,
    require_admin_or_project_manager,
    require_internal_service,
)
from app.models import ProjectCreate, ProjectResponse, ProjectUpdate
from app.services.audit_publisher import publish_project_audit_event
from app.services.manager_client import (
    ManagerServiceError,
    ManagerServiceTimeoutError,
    ManagerServiceUnavailableError,
    get_manager_by_cognito_sub,
    get_manager_by_id,
)
from app.services.project_service import (
    create_project,
    delete_project,
    get_all_projects,
    get_project_by_id,
    get_projects_by_manager,
    update_project,
)

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/projects",
    tags=["Projects"],
)


def publish_project_audit_safely(
    *,
    actor: dict,
    action: str,
    project_id: str,
    before: dict | None = None,
    after: dict | None = None,
) -> None:
    """
    Publishes an audit event without affecting the
    success of the original project operation.
    """

    try:
        publish_project_audit_event(
            actor=actor,
            action=action,
            project_id=project_id,
            before=before,
            after=after,
        )
    except Exception:
        logger.exception(
            "Failed to publish Project audit event. "
            "action=%s project_id=%s",
            action,
            project_id,
        )


def manager_service_http_exception(
    error: RuntimeError,
) -> HTTPException:
    """
    Converts Manager Service communication errors
    into appropriate HTTP responses.
    """

    if isinstance(error, ManagerServiceTimeoutError):
        return HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail=str(error),
        )

    if isinstance(error, ManagerServiceUnavailableError):
        return HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(error),
        )

    if isinstance(error, ManagerServiceError):
        return HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(error),
        )

    return HTTPException(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail="An unexpected service error occurred.",
    )


@router.get(
    "/internal/{project_id}",
    response_model=ProjectResponse,
    include_in_schema=False,
)
def get_project_internal(
    project_id: str,
    _: bool = Depends(require_internal_service),
):
    """
    Retrieves project details for trusted internal services.

    Does not apply end-user role or ownership restrictions.
    """

    project = get_project_by_id(project_id)

    if project is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found.",
        )

    return project


@router.post(
    "",
    response_model=ProjectResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_new_project(
    project: ProjectCreate,
    current_user: dict = Depends(require_admin_or_project_manager),
    manager_http_client: httpx.Client = Depends(get_manager_http_client),
):
    """
    Creates a project.

    Admin:
    Can create a project for any existing Manager.

    Project Manager:
    Can create a project only for themselves.
    """

    project_data = project.model_dump()

    try:
        if "Admin" in current_user["groups"]:
            manager_id = project_data.get("manager_id")

            if not manager_id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Admin must provide a Manager ID.",
                )

            manager = get_manager_by_id(
                manager_http_client,
                manager_id,
            )

            if manager is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Manager not found.",
                )

        else:
            manager = get_manager_by_cognito_sub(
                manager_http_client,
                current_user["sub"],
            )

            if manager is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Manager account not found.",
                )

            manager_id = manager["manager_id"]

        project_data["manager_id"] = manager_id

        created_project = create_project(project_data)

        publish_project_audit_safely(
            actor=current_user,
            action="CREATE",
            project_id=created_project["project_id"],
            after=created_project,
        )

        return created_project

    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(error),
        ) from error

    except (
        ManagerServiceTimeoutError,
        ManagerServiceUnavailableError,
        ManagerServiceError,
    ) as error:
        raise manager_service_http_exception(error) from error


@router.get(
    "/{project_id}",
    response_model=ProjectResponse,
)
def get_project(
    project_id: str,
    current_user: dict = Depends(get_current_user),
    manager_http_client: httpx.Client = Depends(get_manager_http_client),
):
    """
    Retrieves a project by ID.

    Admin: Can retrieve any project.
    Project Manager: Can retrieve only their own projects.
    """

    project = get_project_by_id(project_id)

    if project is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found.",
        )

    groups = current_user["groups"]

    if "Admin" in groups:
        return project

    if "ProjectManager" in groups:
        try:
            manager = get_manager_by_cognito_sub(
                manager_http_client,
                current_user["sub"],
            )

            if manager is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Manager account not found.",
                )

            if project["manager_id"] != manager["manager_id"]:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="You cannot access another Manager's project.",
                )

            return project

        except (
            ManagerServiceTimeoutError,
            ManagerServiceUnavailableError,
            ManagerServiceError,
        ) as error:
            raise manager_service_http_exception(error) from error

    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="You are not authorized to view this project.",
    )


@router.get(
    "",
    response_model=list[ProjectResponse],
)
def get_projects(
    current_user: dict = Depends(get_current_user),
    manager_http_client: httpx.Client = Depends(get_manager_http_client),
):
    """
    Retrieves projects based on the user's role.

    Admin:
    Can view all projects.

    Project Manager:
    Can view only their assigned projects.
    """

    groups = current_user["groups"]

    if "Admin" in groups:
        return get_all_projects()

    if "ProjectManager" in groups:
        try:
            manager = get_manager_by_cognito_sub(
                manager_http_client,
                current_user["sub"],
            )

            if manager is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Manager account not found.",
                )

            return get_projects_by_manager(
                manager["manager_id"]
            )

        except (
            ManagerServiceTimeoutError,
            ManagerServiceUnavailableError,
            ManagerServiceError,
        ) as error:
            raise manager_service_http_exception(error) from error

    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="You are not authorized to view projects.",
    )


@router.put(
    "/{project_id}",
    response_model=ProjectResponse,
)
def replace_project(
    project_id: str,
    project: ProjectUpdate,
    current_user: dict = Depends(get_current_user),
    manager_http_client: httpx.Client = Depends(get_manager_http_client),
):
    """
    Fully updates an existing project.

    Admin:
    Can update any project and reassign its Manager.

    Project Manager:
    Can update only their own project and cannot reassign its Manager.
    """

    groups = current_user["groups"]
    is_admin = "Admin" in groups
    is_manager = "ProjectManager" in groups

    if not is_admin and not is_manager:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to update projects.",
        )

    update_data = project.model_dump(exclude_unset=True)

    try:
        if is_manager and not is_admin:
            if "manager_id" in update_data:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Project Managers cannot reassign a project.",
                )

            manager = get_manager_by_cognito_sub(
                manager_http_client,
                current_user["sub"],
            )

            if manager is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Manager account not found.",
                )

        existing_project = get_project_by_id(project_id)

        if existing_project is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Project not found.",
            )

        if (
            is_manager
            and not is_admin
            and existing_project["manager_id"] != manager["manager_id"]
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You cannot update another Manager's project.",
            )

        updated_project = update_project(
            project_id,
            project,
            partial=False,
            allow_manager_change=is_admin,
        )

        if updated_project is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Project not found.",
            )

        if existing_project != updated_project:
            publish_project_audit_safely(
                actor=current_user,
                action="UPDATE",
                project_id=project_id,
                before=existing_project,
                after=updated_project,
            )

        return updated_project

    except PermissionError as error:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(error),
        ) from error

    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(error),
        ) from error

    except (
        ManagerServiceTimeoutError,
        ManagerServiceUnavailableError,
        ManagerServiceError,
    ) as error:
        raise manager_service_http_exception(error) from error


@router.patch(
    "/{project_id}",
    response_model=ProjectResponse,
)
def partially_update_project(
    project_id: str,
    project: ProjectUpdate,
    current_user: dict = Depends(get_current_user),
    manager_http_client: httpx.Client = Depends(get_manager_http_client),
):
    """
    Partially updates an existing project.

    Admin:
    Can update any project and reassign its Manager.

    Project Manager:
    Can update only their own project and cannot reassign its Manager.
    """

    groups = current_user["groups"]
    is_admin = "Admin" in groups
    is_manager = "ProjectManager" in groups

    if not is_admin and not is_manager:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to update projects.",
        )

    update_data = project.model_dump(exclude_unset=True)

    try:
        if is_manager and not is_admin:
            if "manager_id" in update_data:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Project Managers cannot reassign a project.",
                )

            manager = get_manager_by_cognito_sub(
                manager_http_client,
                current_user["sub"],
            )

            if manager is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Manager account not found.",
                )

        existing_project = get_project_by_id(project_id)

        if existing_project is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Project not found.",
            )

        if (
            is_manager
            and not is_admin
            and existing_project["manager_id"] != manager["manager_id"]
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You cannot update another Manager's project.",
            )

        updated_project = update_project(
            project_id,
            project,
            partial=True,
            allow_manager_change=is_admin,
        )

        if updated_project is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Project not found.",
            )

        if existing_project != updated_project:
            publish_project_audit_safely(
                actor=current_user,
                action="UPDATE",
                project_id=project_id,
                before=existing_project,
                after=updated_project,
            )

        return updated_project

    except PermissionError as error:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(error),
        ) from error

    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(error),
        ) from error

    except (
        ManagerServiceTimeoutError,
        ManagerServiceUnavailableError,
        ManagerServiceError,
    ) as error:
        raise manager_service_http_exception(error) from error


@router.delete(
    "/{project_id}",
    response_model=ProjectResponse,
)
def delete_project_endpoint(
    project_id: str,
    current_user: dict = Depends(
        require_admin_or_project_manager
    ),
    manager_http_client: httpx.Client = Depends(get_manager_http_client),
):
    """
    Deletes a project.

    Admin:
    Can delete any project.

    Project Manager:
    Can delete only their own project.
    """

    is_admin = "Admin" in current_user["groups"]

    try:
        manager = None

        if not is_admin:
            manager = get_manager_by_cognito_sub(
                manager_http_client,
                current_user["sub"],
            )

            if manager is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Manager profile not found.",
                )

        project = get_project_by_id(project_id)

        if project is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Project not found.",
            )

        if (
            not is_admin
            and project["manager_id"] != manager["manager_id"]
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You can only delete your own projects.",
            )

        deleted_project = delete_project(project_id)

        if deleted_project is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Project not found.",
            )

        publish_project_audit_safely(
            actor=current_user,
            action="DELETE",
            project_id=project_id,
            before=deleted_project,
        )

        return deleted_project

    except (
        ManagerServiceTimeoutError,
        ManagerServiceUnavailableError,
        ManagerServiceError,
    ) as error:
        raise manager_service_http_exception(error) from error

    except ClientError as error:
        error_code = error.response.get(
            "Error", {}
        ).get("Code")

        if error_code == "ConditionalCheckFailedException":
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Project not found.",
            ) from error

        raise
