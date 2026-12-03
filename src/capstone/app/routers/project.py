
from fastapi import APIRouter, Depends, HTTPException, status

from ..schema.project import (
    ProjectCreate,
    ProjectResponse,
    ProjectUpdate,
)
from ..services.projects_service import ProjectService
from ..core.dependencies import get_project_service
from ..core.exceptions import ResourceNotFoundError
from ..core.security import get_current_user

router = APIRouter()


def check_project_access(project: dict, current_user: dict):
    groups = current_user.get("cognito:groups", [])
    user_id = current_user.get("sub")

    if "Admin" in groups:
        return

    if "ProjectManager" in groups:
        if project.get("manager_user_id") != user_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You cannot access this project",
            )
        return

    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="You do not have permission to manage projects",
    )


@router.post("/projects", response_model=ProjectResponse, status_code=201)
async def create_project(
    project: ProjectCreate,
    current_user: dict = Depends(get_current_user),
    service: ProjectService = Depends(get_project_service),
):
    groups = current_user.get("cognito:groups", [])

    if "Admin" not in groups and "ProjectManager" not in groups:
        raise HTTPException(status_code=403, detail="Permission denied")

    if (
        "Admin" not in groups
        and project.manager_user_id != current_user.get("sub")
    ):
        raise HTTPException(
            status_code=403,
            detail="You can only create projects assigned to yourself",
        )

    return await service.create_project(
    project,
    actor_id=current_user["sub"],
)


@router.get("/projects/", response_model=list[ProjectResponse])
async def get_all_projects(
    current_user: dict = Depends(get_current_user),
    service: ProjectService = Depends(get_project_service),
):
    projects = await service.get_all_project()

    if "Admin" in current_user.get("cognito:groups", []):
        return projects

    if "ProjectManager" in current_user.get("cognito:groups", []):
        return [
            project for project in projects
            if project.get("manager_user_id") == current_user.get("sub")
        ]

    raise HTTPException(status_code=403, detail="Permission denied")


@router.get("/projects/{project_id}", response_model=ProjectResponse)
async def get_project(
    project_id: str,
    current_user: dict = Depends(get_current_user),
    service: ProjectService = Depends(get_project_service),
):
    project = await service.get_by_id(project_id)

    if project is None:
        raise ResourceNotFoundError("Project not found")

    check_project_access(project, current_user)
    return project


@router.put("/projects/{project_id}", response_model=ProjectResponse)
async def update_project(
    project_id: str,
    project: ProjectUpdate,
    current_user: dict = Depends(get_current_user),
    service: ProjectService = Depends(get_project_service),
):
    existing = await service.get_by_id(project_id)

    if existing is None:
        raise ResourceNotFoundError("Project not found")

    check_project_access(existing, current_user)

    if (
        "Admin" not in current_user.get("cognito:groups", [])
        and project.manager_user_id is not None
        and project.manager_user_id != current_user.get("sub")
    ):
        raise HTTPException(status_code=403, detail="Cannot transfer project ownership")

    return await service.update_project(
    project_id,
    project,
    actor_id=current_user["sub"],
)


@router.patch("/projects/{project_id}", response_model=ProjectResponse)
async def partial_update_project(
    project_id: str,
    project: ProjectUpdate,
    current_user: dict = Depends(get_current_user),
    service: ProjectService = Depends(get_project_service),
):
    existing = await service.get_by_id(project_id)

    if existing is None:
        raise ResourceNotFoundError("Project not found")

    check_project_access(existing, current_user)

    if (
        "Admin" not in current_user.get("cognito:groups", [])
        and project.manager_user_id is not None
        and project.manager_user_id != current_user.get("sub")
    ):
        raise HTTPException(status_code=403, detail="Cannot transfer project ownership")

    return await service.update_project(
    project_id,
    project,
    actor_id=current_user["sub"],
)


@router.delete("/projects/{project_id}", status_code=204)
async def delete_project(
    project_id: str,
    current_user: dict = Depends(get_current_user),
    service: ProjectService = Depends(get_project_service),
):
    existing = await service.get_by_id(project_id)

    if existing is None:
        raise ResourceNotFoundError("Project not found")

    check_project_access(existing, current_user)

    await service.delete_project(
    project_id,
    actor_id=current_user["sub"],
)
