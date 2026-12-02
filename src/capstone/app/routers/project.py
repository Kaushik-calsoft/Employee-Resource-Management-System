
from fastapi import APIRouter, Depends

from ..schema.project import (
    ProjectCreate,
    ProjectResponse,
    ProjectUpdate,
)
from ..services.projects_service import ProjectService
from ..core.dependencies import get_project_service
from ..core.exceptions import (
    ResourceNotFoundError,
    DuplicateResourceError,
)

router = APIRouter()


@router.post("/projects", response_model=ProjectResponse, status_code=201)
async def create_project(project: ProjectCreate,service: ProjectService = Depends(get_project_service)):
    return await service.create_project(project)


@router.get("/projects/", response_model=list[ProjectResponse])
async def get_all_projects(
    service: ProjectService = Depends(get_project_service),
):
    return await service.get_all_project()


@router.get("/projects/{project_id}", response_model=ProjectResponse)
async def get_project(
    project_id: str,
    service: ProjectService = Depends(get_project_service),
):
    project = await service.get_by_id(project_id)

    if project is None:
        raise ResourceNotFoundError("Project not found")

    return project


@router.put("/projects/{project_id}", response_model=ProjectResponse)
async def update_project(project_id: str,project: ProjectUpdate,service: ProjectService = Depends(get_project_service)):
    return await service.update_project(project_id, project)


@router.patch("/projects/{project_id}", response_model=ProjectResponse)
async def partial_update_project(project_id: str,project: ProjectUpdate,service: ProjectService = Depends(get_project_service)):
    return await service.update_project(project_id, project)


@router.delete("/projects/{project_id}", status_code=204)
async def delete_project(
    project_id: str,
    service: ProjectService = Depends(get_project_service),
):
    await service.delete_project(project_id)
