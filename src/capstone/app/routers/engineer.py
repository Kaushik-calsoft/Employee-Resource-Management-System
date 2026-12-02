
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

router = APIRouter()


@router.post("/employees", response_model=EmployeeResponse, status_code=201)
async def create_employee(employee: EmployeeCreate,service: EmployeeService = Depends(get_employee_service)):
    try:
        return await service.create_employee(employee)
    except DuplicateResourceError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.get("/employees/", response_model=list[EmployeeResponse])
async def get_all_employees(service: EmployeeService = Depends(get_employee_service)):
    return await service.get_all_employees()


@router.get("/employees/{employee_id}", response_model=EmployeeResponse)
async def get_employee(employee_id: str,service: EmployeeService = Depends(get_employee_service)):
    employee = await service.get_employee(employee_id)

    if employee is None:
        raise HTTPException(status_code=404, detail="Engineer not found")

    return employee


@router.put("/employees/{employee_id}", response_model=EmployeeResponse)
async def update_employee(employee_id: str,employee: EmployeeUpdate,service: EmployeeService = Depends(get_employee_service)):
    try:
        return await service.update_employee(employee_id, employee)
    except ResourceNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.patch("/employees/{employee_id}", response_model=EmployeeResponse)
async def partial_update_employee(employee_id: str,employee: EmployeeUpdate,service: EmployeeService = Depends(get_employee_service)):
    try:
        return await service.update_employee(employee_id, employee)
    except ResourceNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.delete("/employees/{employee_id}", status_code=204)
async def delete_employee(employee_id: str,service: EmployeeService = Depends(get_employee_service)):
    try:
        await service.delete_employee(employee_id)
    except ResourceNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
