
from fastapi import APIRouter, HTTPException, status, Depends

from ..schema.engineer import (
    EmployeeCreate,
    EmployeeUpdate,
    EmployeeResponse,
)
from ..services.engineer_service import EmployeeService
from ..core.dependencies import get_employee_service
from ..core.exceptions import ResourceNotFoundError
from ..core.security import get_current_user


router = APIRouter()


def is_admin(current_user: dict):
    return "Admin" in current_user.get("cognito:groups", [])


def is_engineer(current_user: dict):
    return "Engineer" in current_user.get("cognito:groups", [])


async def get_linked_engineer(service, current_user):
    cognito_user_id = current_user.get("sub")

    return await service.get_employee_by_cognito_user_id(
        cognito_user_id
    )


def require_admin(current_user):
    if not is_admin(current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin permission required",
        )


@router.post(
    "/employees",
    response_model=EmployeeResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_employee(
    employee: EmployeeCreate,
    service: EmployeeService = Depends(get_employee_service),
    current_user: dict = Depends(get_current_user),
):
    require_admin(current_user)

    return await service.create_employee(
        employee,
        actor_id=current_user["sub"],
    )


@router.get(
    "/employees/",
    response_model=list[EmployeeResponse],
)
async def get_all_employees(
    service: EmployeeService = Depends(get_employee_service),
    current_user: dict = Depends(get_current_user),
):
    require_admin(current_user)

    return await service.get_all_employees()


@router.get(
    "/employees/{employee_id}",
    response_model=EmployeeResponse,
)
async def get_employee(
    employee_id: str,
    service: EmployeeService = Depends(get_employee_service),
    current_user: dict = Depends(get_current_user),
):
    employee = await service.get_employee(employee_id)

    if employee is None:
        raise ResourceNotFoundError("Engineer not found")

    if is_admin(current_user):
        return employee

    if is_engineer(current_user):
        linked_engineer = await get_linked_engineer(
            service,
            current_user,
        )

        if (
            linked_engineer is None
            or linked_engineer["engineer_id"] != employee_id
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You can only view your own Engineer record",
            )

        return employee

    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="You do not have permission to view this Engineer record",
    )


@router.put(
    "/employees/{employee_id}",
    response_model=EmployeeResponse,
)
async def update_employee(
    employee_id: str,
    employee: EmployeeUpdate,
    service: EmployeeService = Depends(get_employee_service),
    current_user: dict = Depends(get_current_user),
):
    require_admin(current_user)

    return await service.update_employee(
        employee_id,
        employee,
        actor_id=current_user["sub"],
    )


@router.patch(
    "/employees/{employee_id}",
    response_model=EmployeeResponse,
)
async def partial_update_employee(
    employee_id: str,
    employee: EmployeeUpdate,
    service: EmployeeService = Depends(get_employee_service),
    current_user: dict = Depends(get_current_user),
):
    require_admin(current_user)

    return await service.update_employee(
        employee_id,
        employee,
        actor_id=current_user["sub"],
    )


@router.delete(
    "/employees/{employee_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_employee(
    employee_id: str,
    service: EmployeeService = Depends(get_employee_service),
    current_user: dict = Depends(get_current_user),
):
    require_admin(current_user)

    await service.delete_employee(
        employee_id,
        actor_id=current_user["sub"],
    )

    return None

@router.get(
    "/employees/department/{department}",
    response_model=list[EmployeeResponse],
)
async def get_employees_by_department(
    department: str,
    service: EmployeeService = Depends(get_employee_service),
    current_user: dict = Depends(get_current_user),
):
    require_admin(current_user)

    return await service.get_employees_by_department(department)