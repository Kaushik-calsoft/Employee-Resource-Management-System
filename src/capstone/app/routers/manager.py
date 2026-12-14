
from fastapi import APIRouter, Depends, HTTPException

from ..schema.manager import ManagerCreate, ManagerResponse
from ..services.manager_service import ManagerService
from ..core.dependencies import get_manager_service
from ..core.security import get_current_user
from ..core.exceptions import ResourceNotFoundError


router = APIRouter()


@router.post(
    "/managers",
    response_model=ManagerResponse,
    status_code=201,
)
async def create_manager(
    manager: ManagerCreate,
    service: ManagerService = Depends(get_manager_service),
    current_user: dict = Depends(get_current_user),
):
    if "Admin" not in current_user.get("cognito:groups", []):
        raise HTTPException(
            status_code=403,
            detail="Permission denied",
        )

    return await service.create_manager(
        manager,
        actor_id=current_user["sub"],
    )


@router.get(
    "/managers/{manager_id}",
    response_model=ManagerResponse,
)
async def get_manager(
    manager_id: str,
    service: ManagerService = Depends(get_manager_service),
    current_user: dict = Depends(get_current_user),
):
    if "Admin" not in current_user.get("cognito:groups", []):
        raise HTTPException(
            status_code=403,
            detail="Permission denied",
        )

    manager = await service.get_by_id(manager_id)

    if manager is None:
        raise ResourceNotFoundError("Manager not found")

    return manager


@router.delete("/managers/{manager_id}")
async def delete_manager(
    manager_id: str,
    service: ManagerService = Depends(get_manager_service),
    current_user: dict = Depends(get_current_user),
):
    if "Admin" not in current_user.get("cognito:groups", []):
        raise HTTPException(
            status_code=403,
            detail="Permission denied",
        )

    return await service.delete_manager(
        manager_id=manager_id,
        actor_id=current_user["sub"],
    )
