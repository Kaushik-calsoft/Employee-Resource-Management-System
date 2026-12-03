
from fastapi import APIRouter, HTTPException, status, Depends

from ..schema.engineer import (
    EmployeeCreate,
    EmployeeUpdate,
    EmployeeResponse,
)
from ..services.engineer_service import EmployeeService
from ..core.dependencies import get_employee_service
from ..core.exceptions import (
    ResourceNotFoundError,
    DuplicateResourceError,
)
from ..core.security import get_current_user

router = APIRouter()


def is_admin(current_user: dict):
    return "Admin" in current_user.get("cognito:groups", [])


def is_engineer(current_user: dict):
    return "Engineer" in current_user.get("cognito:groups", [])


async def get_linked_engineer(service, current_user):
    engineers = await service.get_all_employees()
    cognito_user_id = current_user.get("sub")

    return next(
        (
            engineer
            for engineer in engineers
            if engineer.get("cognito_user_id") == cognito_user_id
        ),
        None,
    )


def require_admin(current_user):
    if not is_admin(current_user):
        raise HTTPException(
            status_code=403,
            detail="Admin permission required",
        )


@router.post("/employees", response_model=EmployeeResponse, status_code=201)
async def create_employee(
    employee: EmployeeCreate,
    service: EmployeeService = Depends(get_employee_service),
    current_user: dict = Depends(get_current_user),
):
    require_admin(current_user)

    try:
        return await service.create_employee(
    employee,
    actor_id=current_user["sub"],
)
    except DuplicateResourceError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.get("/employees/", response_model=list[EmployeeResponse])
async def get_all_employees(
    service: EmployeeService = Depends(get_employee_service),
    current_user: dict = Depends(get_current_user),
):
    require_admin(current_user)
    return await service.get_all_employees()


@router.get("/employees/{employee_id}", response_model=EmployeeResponse)
async def get_employee(
    employee_id: str,
    service: EmployeeService = Depends(get_employee_service),
    current_user: dict = Depends(get_current_user),
):
    employee = await service.get_employee(employee_id)

    if employee is None:
        raise HTTPException(status_code=404, detail="Engineer not found")

    if is_admin(current_user):
        return employee

    if is_engineer(current_user):
        linked_engineer = await get_linked_engineer(service, current_user)

        if linked_engineer is None or linked_engineer["engineer_id"] != employee_id:
            raise HTTPException(
                status_code=403,
                detail="You can only view your own Engineer record",
            )

        return employee

    raise HTTPException(
        status_code=403,
        detail="You do not have permission to view this Engineer record",
    )


@router.put("/employees/{employee_id}", response_model=EmployeeResponse)
async def update_employee(
    employee_id: str,
    employee: EmployeeUpdate,
    service: EmployeeService = Depends(get_employee_service),
    current_user: dict = Depends(get_current_user),
):
    require_admin(current_user)

    try:
        return await service.update_employee(
    employee_id,
    employee,
    actor_id=current_user["sub"],
)
    except ResourceNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.patch("/employees/{employee_id}", response_model=EmployeeResponse)
async def partial_update_employee(
    employee_id: str,
    employee: EmployeeUpdate,
    service: EmployeeService = Depends(get_employee_service),
    current_user: dict = Depends(get_current_user),
):
    require_admin(current_user)

    try:
        return await service.update_employee(
    employee_id,
    employee,
    actor_id=current_user["sub"],
)
    except ResourceNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.delete("/employees/{employee_id}", status_code=204)
async def delete_employee(
    employee_id: str,
    service: EmployeeService = Depends(get_employee_service),
    current_user: dict = Depends(get_current_user),
):
    require_admin(current_user)

    try:
        await service.delete_employee(
    employee_id,
    actor_id=current_user["sub"],
)
    except ResourceNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
