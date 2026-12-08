
from fastapi import APIRouter, Depends, HTTPException, status

from ..schema.allocation import (
    AllocationCreate,
    AllocationResponse,
    AllocationUpdate,
)
from ..services.allocation_service import AllocationService
from ..core.dependencies import (
    get_allocation_service,
    get_manager_repository,
)
from ..core.exceptions import ResourceNotFoundError
from ..core.security import get_current_user


router = APIRouter()


def get_user_groups(current_user: dict):
    return current_user.get("cognito:groups", [])


def is_admin(current_user: dict):
    return "Admin" in get_user_groups(current_user)


async def get_engineer_for_user(service, current_user):
    cognito_user_id = current_user.get("sub")

    return await service.engineer_repository.get_by_cognito_user_id(
        cognito_user_id
    )


async def get_current_manager_id(current_user, manager_repository):
    manager = await manager_repository.get_by_cognito_user_id(
        current_user.get("sub")
    )

    if manager is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Manager profile not found",
        )

    return manager["manager_id"]


async def check_project_manager_access(
    service,
    project_id,
    current_user,
    manager_repository,
):
    project = await service.project_repository.get_by_id(project_id)

    if project is None:
        raise ResourceNotFoundError("Project not found")

    manager_id = await get_current_manager_id(
        current_user,
        manager_repository,
    )

    if project.get("manager_id") != manager_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You cannot manage allocations for this project",
        )

    return project


async def check_allocation_access(
    service,
    allocation,
    current_user,
    manager_repository,
):
    groups = get_user_groups(current_user)

    if is_admin(current_user):
        return

    if "ProjectManager" in groups:
        await check_project_manager_access(
            service,
            allocation["project_id"],
            current_user,
            manager_repository,
        )
        return

    if "Engineer" in groups:
        engineer = await get_engineer_for_user(
            service,
            current_user,
        )

        if (
            engineer is None
            or engineer["engineer_id"] != allocation["engineer_id"]
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You can only access your own allocations",
            )

        return

    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Access denied",
    )


def validate_allocation_update(allocation: AllocationUpdate):
    for field in allocation.model_fields_set:
        if getattr(allocation, field) is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"{field} cannot be null",
            )


@router.get(
    "/allocation/",
    response_model=list[AllocationResponse],
)
async def get_all_allocations(
    service: AllocationService = Depends(get_allocation_service),
    current_user: dict = Depends(get_current_user),
    manager_repository=Depends(get_manager_repository),
):
    groups = get_user_groups(current_user)

    # Admin can retrieve all allocations.
    if is_admin(current_user):
        return await service.get_all()

    # Project Manager retrieves allocations only for their projects.
    if "ProjectManager" in groups:
        manager_id = await get_current_manager_id(
            current_user,
            manager_repository,
        )

        projects = await service.project_repository.get_by_manager_id(
            manager_id
        )

        allocations = []

        for project in projects:
            project_allocations = (
                await service.allocation_repository.get_by_project_id(
                    project["project_id"]
                )
            )

            allocations.extend(project_allocations)

        return allocations

    # Engineer retrieves only their own allocations.
    if "Engineer" in groups:
        engineer = await get_engineer_for_user(
            service,
            current_user,
        )

        if engineer is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Engineer account is not linked to an ERMS record",
            )

        return await service.allocation_repository.get_by_engineer_id(
            engineer["engineer_id"]
        )

    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Access denied",
    )


@router.get(
    "/allocation/{allocation_id}",
    response_model=AllocationResponse,
)
async def get_by_id(
    allocation_id: str,
    service: AllocationService = Depends(get_allocation_service),
    current_user: dict = Depends(get_current_user),
    manager_repository=Depends(get_manager_repository),
):
    allocation = await service.get_by_id(allocation_id)

    if allocation is None:
        raise ResourceNotFoundError("Allocation not found")

    await check_allocation_access(
        service,
        allocation,
        current_user,
        manager_repository,
    )

    return allocation


@router.post(
    "/allocation",
    response_model=AllocationResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_allocation(
    allocation: AllocationCreate,
    service: AllocationService = Depends(get_allocation_service),
    current_user: dict = Depends(get_current_user),
    manager_repository=Depends(get_manager_repository),
):
    groups = get_user_groups(current_user)

    if is_admin(current_user):
        pass

    elif "ProjectManager" in groups:
        await check_project_manager_access(
            service,
            allocation.project_id,
            current_user,
            manager_repository,
        )

    else:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to create allocations",
        )

    return await service.create(
        allocation,
        actor_id=current_user["sub"],
    )


@router.put(
    "/allocation/{allocation_id}",
    response_model=AllocationResponse,
)
async def update_allocation(
    allocation_id: str,
    allocation: AllocationUpdate,
    service: AllocationService = Depends(get_allocation_service),
    current_user: dict = Depends(get_current_user),
    manager_repository=Depends(get_manager_repository),
):
    existing = await service.get_by_id(allocation_id)

    if existing is None:
        raise ResourceNotFoundError("Allocation not found")

    validate_allocation_update(allocation)

    groups = get_user_groups(current_user)

    if is_admin(current_user):
        pass

    elif "ProjectManager" in groups:
        await check_allocation_access(
            service,
            existing,
            current_user,
            manager_repository,
        )

        if "project_id" in allocation.model_fields_set:
            await check_project_manager_access(
                service,
                allocation.project_id,
                current_user,
                manager_repository,
            )

    else:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to update allocations",
        )

    return await service.update_allocation(
        allocation_id,
        allocation,
        actor_id=current_user["sub"],
    )


@router.patch(
    "/allocation/{allocation_id}",
    response_model=AllocationResponse,
)
async def partial_update(
    allocation_id: str,
    allocation: AllocationUpdate,
    service: AllocationService = Depends(get_allocation_service),
    current_user: dict = Depends(get_current_user),
    manager_repository=Depends(get_manager_repository),
):
    existing = await service.get_by_id(allocation_id)

    if existing is None:
        raise ResourceNotFoundError("Allocation not found")

    validate_allocation_update(allocation)

    groups = get_user_groups(current_user)

    if is_admin(current_user):
        pass

    elif "ProjectManager" in groups:
        await check_allocation_access(
            service,
            existing,
            current_user,
            manager_repository,
        )

        if "project_id" in allocation.model_fields_set:
            await check_project_manager_access(
                service,
                allocation.project_id,
                current_user,
                manager_repository,
            )

    else:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to update allocations",
        )

    return await service.update_allocation(
        allocation_id,
        allocation,
        actor_id=current_user["sub"],
    )


@router.delete(
    "/allocation/{allocation_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_allocation(
    allocation_id: str,
    service: AllocationService = Depends(get_allocation_service),
    current_user: dict = Depends(get_current_user),
    manager_repository=Depends(get_manager_repository),
):
    allocation = await service.get_by_id(allocation_id)

    if allocation is None:
        raise ResourceNotFoundError("Allocation not found")

    groups = get_user_groups(current_user)

    if is_admin(current_user):
        pass

    elif "ProjectManager" in groups:
        await check_allocation_access(
            service,
            allocation,
            current_user,
            manager_repository,
        )

    else:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to delete allocations",
        )

    await service.delete_allocation(
        allocation_id,
        actor_id=current_user["sub"],
    )

    return None
