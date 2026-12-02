
from fastapi import APIRouter, Depends

from ..schema.allocation import (
    AllocationCreate,
    AllocationResponse,
    AllocationUpdate,
)

from ..services.allocation_service import AllocationService
from ..core.dependencies import get_allocation_service
from ..core.exceptions import ResourceNotFoundError

router = APIRouter()


@router.get("/allocation/", response_model=list[AllocationResponse])
async def get_all_allocations(
    service: AllocationService = Depends(get_allocation_service),
):
    return await service.get_all()


@router.get("/allocation/{allocation_id}", response_model=AllocationResponse)
async def get_by_id(
    allocation_id: str,
    service: AllocationService = Depends(get_allocation_service),
):
    allocation = await service.get_by_id(allocation_id)

    if allocation is None:
        raise ResourceNotFoundError("Allocation not found")

    return allocation


@router.post("/allocation", response_model=AllocationResponse, status_code=201)
async def create_allocation(
    allocation: AllocationCreate,
    service: AllocationService = Depends(get_allocation_service),
):
    return await service.create(allocation)


@router.put("/allocation/{allocation_id}", response_model=AllocationResponse)
async def update_allocation(
    allocation_id: str,
    allocation: AllocationUpdate,
    service: AllocationService = Depends(get_allocation_service),
):
    return await service.update_allocation(allocation_id, allocation)


@router.patch("/allocation/{allocation_id}", response_model=AllocationResponse)
async def partial_update(
    allocation_id: str,
    allocation: AllocationUpdate,
    service: AllocationService = Depends(get_allocation_service),
):
    return await service.update_allocation(allocation_id, allocation)


@router.delete("/allocation/{allocation_id}", status_code=204)
async def delete_allocation(
    allocation_id: str,
    service: AllocationService = Depends(get_allocation_service),
):
    await service.delete_allocation(allocation_id)
