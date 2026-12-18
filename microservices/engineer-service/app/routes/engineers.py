
from fastapi import APIRouter, Depends, HTTPException, status
from botocore.exceptions import ClientError

from app.dependencies import require_admin
from app.exception import EngineerNotFoundError
from app.models import EngineerCreate, EngineerResponse, EngineerUpdate
from app.services.engineer_service import (
    create_engineer as create_engineer_record,
    delete_engineer as delete_engineer_record,
    get_engineer as get_engineer_record,
    get_all_engineers as get_all_engineers_records,
    update_engineer as update_engineer_record,
)


router = APIRouter(prefix="/engineers", tags=["Engineers"])


@router.post(
    "",
    response_model=EngineerResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_admin)],
)
def create_engineer_endpoint(engineer_data: EngineerCreate):
    try:
        return create_engineer_record(engineer_data)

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
    dependencies=[Depends(require_admin)],
)
def put_engineer_endpoint(
    engineer_id: str,
    engineer_data: EngineerUpdate,
):
    try:
        return update_engineer_record(
            engineer_id=engineer_id,
            engineer_data=engineer_data,
            partial=False,
        )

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
    dependencies=[Depends(require_admin)],
)
def patch_engineer_endpoint(
    engineer_id: str,
    engineer_data: EngineerUpdate,
):
    try:
        return update_engineer_record(
            engineer_id=engineer_id,
            engineer_data=engineer_data,
            partial=True,
        )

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
    dependencies=[Depends(require_admin)],
)
def delete_engineer_endpoint(engineer_id: str):
    try:
        delete_engineer_record(engineer_id)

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
