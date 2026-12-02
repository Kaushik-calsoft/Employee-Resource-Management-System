
from fastapi import Request

from ..repository.dynamodb_engineer_repo import DynamoDBEngineerRepository
from ..repository.dynamo_projects_repo import DynamoDBProjectRepository
from ..repository.dynamodb_allocation_repo import DynamoDBAllocationRepository
from ..repository.dynamodb_audit_repo import DynamoDBAuditRepository

from ..services.allocation_service import AllocationService
from ..services.engineer_service import EmployeeService
from ..services.projects_service import ProjectService

def get_dynamodb_table(request: Request):
    return request.app.state.table


def get_engineer_repository(request: Request):
    table = get_dynamodb_table(request)
    return DynamoDBEngineerRepository(table)


def get_project_repository(request: Request):
    table = get_dynamodb_table(request)
    return DynamoDBProjectRepository(table)


def get_allocation_repository(request: Request):
    table = get_dynamodb_table(request)
    return DynamoDBAllocationRepository(table)


def get_audit_repository(request: Request):
    table = get_dynamodb_table(request)
    return DynamoDBAuditRepository(table)


def get_allocation_service(request: Request):
    table = get_dynamodb_table(request)

    allocation_repository = DynamoDBAllocationRepository(table)
    engineer_repository = DynamoDBEngineerRepository(table)
    project_repository = DynamoDBProjectRepository(table)

    return AllocationService(
        allocation_repository,
        engineer_repository,
        project_repository,
    )
def get_employee_service(request: Request):
    table = get_dynamodb_table(request)

    engineer_repository = DynamoDBEngineerRepository(table)
    audit_repository = DynamoDBAuditRepository(table)

    return EmployeeService(
        engineer_repository,
        audit_repository,
    )
def get_project_service(request: Request):
    table = get_dynamodb_table(request)

    project_repository = DynamoDBProjectRepository(table)
    audit_repository = DynamoDBAuditRepository(table)

    return ProjectService(
        project_repository,
        audit_repository,
    )


def get_allocation_service(request: Request):
    table = get_dynamodb_table(request)

    allocation_repository = DynamoDBAllocationRepository(table)
    engineer_repository = DynamoDBEngineerRepository(table)
    project_repository = DynamoDBProjectRepository(table)
    audit_repository = DynamoDBAuditRepository(table)

    return AllocationService(
        allocation_repository,
        engineer_repository,
        project_repository,
        audit_repository,
    )
