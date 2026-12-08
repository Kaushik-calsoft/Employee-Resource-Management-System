
from fastapi import APIRouter, Depends, HTTPException, status

from ..schema.project import (
    ProjectCreate,
    ProjectResponse,
    ProjectUpdate,
)
from ..services.projects_service import ProjectService
from ..core.dependencies import (
    get_project_service,
    get_project_repository,
    get_manager_repository,
)
from ..core.exceptions import ResourceNotFoundError
from ..core.security import get_current_user


router = APIRouter()


async def get_current_manager_id(current_user: dict, manager_repository):
    cognito_user_id = current_user.get("sub")

    manager = await manager_repository.get_by_cognito_user_id(
        cognito_user_id
    )

    if manager is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Manager profile not found",
        )

    return manager["manager_id"]


async def check_project_access(
    project: dict,
    current_user: dict,
    manager_repository,
):
    groups = current_user.get("cognito:groups", [])

    if "Admin" in groups:
        return

    if "ProjectManager" in groups:
        manager_id = await get_current_manager_id(
            current_user,
            manager_repository,
        )

        if project.get("manager_id") != manager_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You cannot access this project",
            )
        return

    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="You do not have permission to manage projects",
    )


async def validate_manager_assignment(
    project: ProjectUpdate,
    current_user: dict,
    manager_repository,
):
    if "manager_id" not in project.model_fields_set:
        return

    if project.manager_id is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Manager ID cannot be null",
        )

    groups = current_user.get("cognito:groups", [])

    if "Admin" in groups:
        return

    if "ProjectManager" in groups:
        manager_id = await get_current_manager_id(
            current_user,
            manager_repository,
        )

        if project.manager_id != manager_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Cannot transfer project ownership",
            )


@router.post(
    "/projects",
    response_model=ProjectResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_project(
    project: ProjectCreate,
    current_user: dict = Depends(get_current_user),
    service: ProjectService = Depends(get_project_service),
    manager_repository=Depends(get_manager_repository),
):
    groups = current_user.get("cognito:groups", [])

    if "Admin" not in groups and "ProjectManager" not in groups:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Permission denied",
        )

    if "ProjectManager" in groups and "Admin" not in groups:
        manager_id = await get_current_manager_id(
            current_user,
            manager_repository,
        )

        if project.manager_id != manager_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You can only create projects assigned to yourself",
            )

    return await service.create_project(
        project,
        actor_id=current_user["sub"],
    )


@router.get(
    "/projects/",
    response_model=list[ProjectResponse],
)
async def get_all_projects(
    current_user: dict = Depends(get_current_user),
    service: ProjectService = Depends(get_project_service),
    project_repository=Depends(get_project_repository),
    manager_repository=Depends(get_manager_repository),
):
    groups = current_user.get("cognito:groups", [])

    if "Admin" in groups:
        # Admin can retrieve ALL existing projects.
        projects = await service.get_all_project()

    elif "ProjectManager" in groups:
        # Project Manager can retrieve only their own projects.
        manager_id = await get_current_manager_id(
            current_user,
            manager_repository,
        )

        projects = await project_repository.get_by_manager_id(
            manager_id
        )

    else:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Permission denied",
        )

    return projects


@router.get(
    "/projects/{project_id}",
    response_model=ProjectResponse,
)
async def get_project(
    project_id: str,
    current_user: dict = Depends(get_current_user),
    service: ProjectService = Depends(get_project_service),
    manager_repository=Depends(get_manager_repository),
):
    project = await service.get_by_id(project_id)

    if project is None:
        raise ResourceNotFoundError("Project not found")

    await check_project_access(
        project,
        current_user,
        manager_repository,
    )

    return project


@router.put(
    "/projects/{project_id}",
    response_model=ProjectResponse,
)
async def update_project(
    project_id: str,
    project: ProjectUpdate,
    current_user: dict = Depends(get_current_user),
    service: ProjectService = Depends(get_project_service),
    manager_repository=Depends(get_manager_repository),
):
    existing = await service.get_by_id(project_id)

    if existing is None:
        raise ResourceNotFoundError("Project not found")

    await check_project_access(
        existing,
        current_user,
        manager_repository,
    )

    await validate_manager_assignment(
        project,
        current_user,
        manager_repository,
    )

    return await service.update_project(
        project_id,
        project,
        actor_id=current_user["sub"],
    )


@router.patch(
    "/projects/{project_id}",
    response_model=ProjectResponse,
)
async def partial_update_project(
    project_id: str,
    project: ProjectUpdate,
    current_user: dict = Depends(get_current_user),
    service: ProjectService = Depends(get_project_service),
    manager_repository=Depends(get_manager_repository),
):
    existing = await service.get_by_id(project_id)

    if existing is None:
        raise ResourceNotFoundError("Project not found")

    await check_project_access(
        existing,
        current_user,
        manager_repository,
    )

    await validate_manager_assignment(
        project,
        current_user,
        manager_repository,
    )

    return await service.update_project(
        project_id,
        project,
        actor_id=current_user["sub"],
    )


@router.delete(
    "/projects/{project_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_project(
    project_id: str,
    current_user: dict = Depends(get_current_user),
    service: ProjectService = Depends(get_project_service),
    manager_repository=Depends(get_manager_repository),
):
    existing = await service.get_by_id(project_id)

    if existing is None:
        raise ResourceNotFoundError("Project not found")

    await check_project_access(
        existing,
        current_user,
        manager_repository,
    )

    await service.delete_project(
        project_id,
        actor_id=current_user["sub"],
    )

    return None
