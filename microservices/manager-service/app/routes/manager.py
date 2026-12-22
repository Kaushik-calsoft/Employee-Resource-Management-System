import logging

from botocore.exceptions import ClientError
from fastapi import APIRouter, Depends, HTTPException, status

from app.dependencies import (
    get_current_user,
    require_admin,
    require_internal_service,
)
from app.models import ManagerCreate, ManagerResponse
from app.services.audit_publisher import publish_manager_audit_event
from app.services.manager_service import create_manager as create_manager_record
from app.services.manager_service import delete_manager as delete_manager_record
from app.services.manager_service import get_manager as get_manager_record
from app.services.manager_service import (
    get_manager_by_cognito_sub as get_manager_by_cognito_sub_record,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/managers", tags=["Managers"])


@router.post(
    "",
    response_model=ManagerResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_admin)],
)
def create_manager_endpoint(
    manager_data: ManagerCreate,
    current_user: dict = Depends(get_current_user),
):
    try:
        manager = create_manager_record(manager_data)

        try:
            publish_manager_audit_event(
                current_user=current_user,
                action="CREATE",
                manager_id=manager["manager_id"],
                after=manager,
            )
        except Exception:
            logger.exception(
                "Manager created, but audit publishing failed. manager_id=%s",
                manager["manager_id"],
            )

        return manager

    except ClientError as exc:
        error_code = exc.response["Error"]["Code"]

        if error_code == "UsernameExistsException":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A Manager account with this email already exists.",
            ) from exc

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to create Manager.",
        ) from exc

    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to create Manager.",
        ) from exc


# Internal endpoint: accessible only to authenticated services.
@router.get(
    "/internal/by-cognito-sub/{cognito_sub}",
    response_model=ManagerResponse,
    include_in_schema=False,
    dependencies=[Depends(require_internal_service)],
)
def get_manager_by_cognito_sub_endpoint(cognito_sub: str):
    try:
        manager = get_manager_by_cognito_sub_record(cognito_sub)

        if not manager:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Manager not found.",
            )

        return manager

    except ClientError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to retrieve Manager.",
        ) from exc


# Internal endpoint: accessible only to authenticated services.
@router.get(
    "/internal/{manager_id}",
    response_model=ManagerResponse,
    include_in_schema=False,
    dependencies=[Depends(require_internal_service)],
)
def get_manager_internal_endpoint(manager_id: str):
    try:
        return get_manager_record(manager_id)

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Manager not found.",
        ) from exc

    except ClientError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to retrieve Manager.",
        ) from exc


@router.get(
    "/{manager_id}",
    response_model=ManagerResponse,
    dependencies=[Depends(require_admin)],
)
def get_manager_endpoint(manager_id: str):
    try:
        return get_manager_record(manager_id)

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Manager not found.",
        ) from exc

    except ClientError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to retrieve Manager.",
        ) from exc


@router.delete(
    "/{manager_id}",
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(require_admin)],
)
def delete_manager_endpoint(
    manager_id: str,
    current_user: dict = Depends(get_current_user),
):
    try:
        deleted_manager = delete_manager_record(manager_id)

        try:
            publish_manager_audit_event(
                current_user=current_user,
                action="DELETE",
                manager_id=manager_id,
                before=deleted_manager,
            )
        except Exception:
            logger.exception(
                "Manager deleted, but audit publishing failed. manager_id=%s",
                manager_id,
            )

        return {
            "message": "Manager and Cognito account deleted successfully.",
            "manager_id": manager_id,
        }

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Manager or associated Cognito user not found.",
        ) from exc

    except ClientError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to delete Manager.",
        ) from exc

    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to delete Manager.",
        ) from exc
