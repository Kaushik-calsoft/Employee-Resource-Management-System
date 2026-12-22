
import logging

from botocore.exceptions import ClientError
from fastapi import APIRouter, Depends, HTTPException, status

from app.dependencies import require_admin
from app.exception import EngineerNotFoundError
from app.models import EngineerCreate, EngineerResponse, EngineerUpdate
from app.services.audit_publisher import publish_engineer_audit_event
from app.services.engineer_service import create_engineer as create_engineer_record
from app.services.engineer_service import delete_engineer as delete_engineer_record
from app.services.engineer_service import get_all_engineers as get_all_engineers_records
from app.services.engineer_service import get_engineer as get_engineer_record
from app.services.engineer_service import update_engineer as update_engineer_record

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/engineers",
    tags=["Engineers"],
)


def publish_engineer_audit_safely(
    *,
    current_user: dict,
    action: str,
    engineer_id: str,
    before: dict | None = None,
    after: dict | None = None,
) -> None:
    """Publish audit events without affecting successful business operations."""

    try:
        publish_engineer_audit_event(
            action=action,
            engineer_id=engineer_id,
            current_user=current_user,
            before=before,
            after=after,
        )

    except Exception:
        logger.exception(
            "Failed to publish Engineer audit event. "
            "action=%s engineer_id=%s",
            action,
            engineer_id,
        )


@router.post(
    "",
    response_model=EngineerResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_engineer_endpoint(
    engineer_data: EngineerCreate,
    current_user: dict = Depends(require_admin),
):
    try:
        created_engineer = create_engineer_record(engineer_data)

        publish_engineer_audit_safely(
            current_user=current_user,
            action="CREATE",
            engineer_id=created_engineer["engineer_id"],
            after=created_engineer,
        )

        return created_engineer

    except ClientError as exc:
        error_code = exc.response["Error"]["Code"]

        if error_code == "UsernameExistsException":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An engineer account with this email already exists.",
            ) from exc

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to create engineer.",
        ) from exc

    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to create engineer.",
        ) from exc


@router.get(
    "",
    response_model=list[EngineerResponse],
    dependencies=[Depends(require_admin)],
)
def get_all_engineers_endpoint():
    try:
        return get_all_engineers_records()

    except ClientError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to retrieve engineers.",
        ) from exc


@router.get(
    "/{engineer_id}",
    response_model=EngineerResponse,
    dependencies=[Depends(require_admin)],
)
def get_engineer_endpoint(engineer_id: str):
    try:
        return get_engineer_record(engineer_id)

    except EngineerNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Engineer not found.",
        ) from exc

    except ClientError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to retrieve engineer.",
        ) from exc


@router.put(
    "/{engineer_id}",
    response_model=EngineerResponse,
)
def put_engineer_endpoint(
    engineer_id: str,
    engineer_data: EngineerUpdate,
    current_user: dict = Depends(require_admin),
):
    try:
        existing_engineer = get_engineer_record(engineer_id)

        updated_engineer = update_engineer_record(
            engineer_id=engineer_id,
            engineer_data=engineer_data,
            partial=False,
        )

        if existing_engineer != updated_engineer:
            publish_engineer_audit_safely(
                current_user=current_user,
                action="UPDATE",
                engineer_id=engineer_id,
                before=existing_engineer,
                after=updated_engineer,
            )

        return updated_engineer

    except EngineerNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Engineer not found.",
        ) from exc

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    except ClientError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to update engineer.",
        ) from exc


@router.patch(
    "/{engineer_id}",
    response_model=EngineerResponse,
)
def patch_engineer_endpoint(
    engineer_id: str,
    engineer_data: EngineerUpdate,
    current_user: dict = Depends(require_admin),
):
    try:
        existing_engineer = get_engineer_record(engineer_id)

        updated_engineer = update_engineer_record(
            engineer_id=engineer_id,
            engineer_data=engineer_data,
            partial=True,
        )

        if existing_engineer != updated_engineer:
            publish_engineer_audit_safely(
                current_user=current_user,
                action="UPDATE",
                engineer_id=engineer_id,
                before=existing_engineer,
                after=updated_engineer,
            )

        return updated_engineer

    except EngineerNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Engineer not found.",
        ) from exc

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    except ClientError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to update engineer.",
        ) from exc


@router.delete(
    "/{engineer_id}",
    status_code=status.HTTP_200_OK,
)
def delete_engineer_endpoint(
    engineer_id: str,
    current_user: dict = Depends(require_admin),
):
    try:
        deleted_engineer = delete_engineer_record(engineer_id)

        publish_engineer_audit_safely(
            current_user=current_user,
            action="DELETE",
            engineer_id=engineer_id,
            before=deleted_engineer,
        )

        return {
            "message": "Engineer and Cognito account deleted successfully.",
            "engineer_id": engineer_id,
        }

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Engineer or associated Cognito user not found.",
        ) from exc

    except ClientError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to delete engineer.",
        ) from exc

    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to delete engineer.",
        ) from exc
