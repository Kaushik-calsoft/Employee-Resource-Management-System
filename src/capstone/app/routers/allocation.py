
from fastapi import APIRouter, Depends, HTTPException, status

from ..schema.allocation import (
    AllocationCreate,
    AllocationResponse,
    AllocationUpdate,
)
from ..services.allocation_service import AllocationService
from ..core.dependencies import get_allocation_service
from ..core.exceptions import ResourceNotFoundError
from ..core.security import get_current_user

router = APIRouter()


def get_user_groups(current_user: dict):
    return current_user.get("cognito:groups", [])


def is_admin(current_user: dict):
    return "Admin" in get_user_groups(current_user)


async def get_engineer_for_user(service, current_user):
    cognito_user_id = current_user.get("sub")
    engineers = await service.engineer_repository.get_all()

    return next(
        (
            engineer
            for engineer in engineers
            if engineer.get("cognito_user_id") == cognito_user_id
        ),
        None,
    )


async def check_project_manager_access(service, project_id, current_user):
    project = await service.project_repository.get_by_id(project_id)

    if project is None:
        raise ResourceNotFoundError("Project not found")

    if project.get("manager_user_id") != current_user.get("sub"):
        raise HTTPException(
            status_code=403,
            detail="You cannot manage allocations for this project",
        )

    return project


async def check_allocation_access(service, allocation, current_user):
    groups = get_user_groups(current_user)

    if is_admin(current_user):
        return

    if "ProjectManager" in groups:
        await check_project_manager_access(
            service,
            allocation["project_id"],
            current_user,
        )
        return

    if "Engineer" in groups:
        engineer = await get_engineer_for_user(service, current_user)

        if engineer is None or engineer["engineer_id"] != allocation["engineer_id"]:
            raise HTTPException(
                status_code=403,
                detail="You can only access your own allocations",
            )
        return

    raise HTTPException(status_code=403, detail="Access denied")


@router.get("/allocation/", response_model=list[AllocationResponse])
async def get_all_allocations(
    service: AllocationService = Depends(get_allocation_service),
    current_user: dict = Depends(get_current_user),
):
    groups = get_user_groups(current_user)
    allocations = await service.get_all()

    if is_admin(current_user):
        return allocations

    if "ProjectManager" in groups:
        result = []

        for allocation in allocations:
            project = await service.project_repository.get_by_id(allocation["project_id"])
            if project and project.get("manager_user_id") == current_user.get("sub"):
                result.append(allocation)

        return result

    if "Engineer" in groups:
        engineer = await get_engineer_for_user(service, current_user)

        if engineer is None:
            raise HTTPException(
                status_code=403,
                detail="Engineer account is not linked to an ERMS record",
            )

        return [
            allocation
            for allocation in allocations
            if allocation["engineer_id"] == engineer["engineer_id"]
        ]

    raise HTTPException(status_code=403, detail="Access denied")


@router.get("/allocation/{allocation_id}", response_model=AllocationResponse)
async def get_by_id(
    allocation_id: str,
    service: AllocationService = Depends(get_allocation_service),
    current_user: dict = Depends(get_current_user),
):
    allocation = await service.get_by_id(allocation_id)

    if allocation is None:
        raise ResourceNotFoundError("Allocation not found")

    await check_allocation_access(service, allocation, current_user)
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
):
    groups = get_user_groups(current_user)

    if is_admin(current_user):
        pass
    elif "ProjectManager" in groups:
        await check_project_manager_access(
            service,
            allocation.project_id,
            current_user,
        )
    else:
        raise HTTPException(
            status_code=403,
            detail="You do not have permission to create allocations",
        )

    return await service.create(
    allocation,
    actor_id=current_user["sub"],
)


@router.put("/allocation/{allocation_id}", response_model=AllocationResponse)
async def update_allocation(
    allocation_id: str,
    allocation: AllocationUpdate,
    service: AllocationService = Depends(get_allocation_service),
    current_user: dict = Depends(get_current_user),
):
    existing = await service.get_by_id(allocation_id)

    if existing is None:
        raise ResourceNotFoundError("Allocation not found")

    groups = get_user_groups(current_user)

    if is_admin(current_user):
        pass
    elif "ProjectManager" in groups:
        await check_allocation_access(service, existing, current_user)

        if allocation.project_id is not None:
            await check_project_manager_access(
                service,
                allocation.project_id,
                current_user,
            )
    else:
        raise HTTPException(
            status_code=403,
            detail="You do not have permission to update allocations",
        )

    return await service.update_allocation(
    allocation_id,
    allocation,
    actor_id=current_user["sub"],
)


@router.patch("/allocation/{allocation_id}", response_model=AllocationResponse)
async def partial_update(
    allocation_id: str,
    allocation: AllocationUpdate,
    service: AllocationService = Depends(get_allocation_service),
    current_user: dict = Depends(get_current_user),
):
    existing = await service.get_by_id(allocation_id)

    if existing is None:
        raise ResourceNotFoundError("Allocation not found")

    groups = get_user_groups(current_user)

    if is_admin(current_user):
        pass
    elif "ProjectManager" in groups:
        await check_allocation_access(service, existing, current_user)

        if allocation.project_id is not None:
            await check_project_manager_access(
                service,
                allocation.project_id,
                current_user,
            )
    else:
        raise HTTPException(
            status_code=403,
            detail="You do not have permission to update allocations",
        )

    return await service.update_allocation(
    allocation_id,
    allocation,
    actor_id=current_user["sub"],
)


@router.delete("/allocation/{allocation_id}", status_code=204)
async def delete_allocation(
    allocation_id: str,
    service: AllocationService = Depends(get_allocation_service),
    current_user: dict = Depends(get_current_user),
):
    allocation = await service.get_by_id(allocation_id)

    if allocation is None:
        raise ResourceNotFoundError("Allocation not found")

    groups = get_user_groups(current_user)

    if is_admin(current_user):
        pass
    elif "ProjectManager" in groups:
        await check_allocation_access(service, allocation, current_user)
    else:
        raise HTTPException(
            status_code=403,
            detail="You do not have permission to delete allocations",
        )

    await service.delete_allocation(
    allocation_id,
    actor_id=current_user["sub"],
)
