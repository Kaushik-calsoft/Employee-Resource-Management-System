
from fastapi import APIRouter, Depends, HTTPException

from ..schema.audit import AuditResponse
from ..core.dependencies import get_audit_repository
from ..core.security import require_role
from ..services.audit_service import AuditService


router = APIRouter()


def get_audit_service(repository=Depends(get_audit_repository)):
    return AuditService(repository)


@router.get(
    "/audit/",
    response_model=list[AuditResponse],
)
async def get_all_audits(
    service: AuditService = Depends(get_audit_service),
    current_user: dict = Depends(require_role(["Admin"])),
):
    return await service.get_all()


@router.get(
    "/audit/{event_id}",
    response_model=AuditResponse,
)
async def get_by_id(
    event_id: str,
    service: AuditService = Depends(get_audit_service),
    current_user: dict = Depends(require_role(["Admin"])),
):
    audit = await service.get_by_id(event_id)

    if audit is None:
        raise HTTPException(
            status_code=404,
            detail="Audit not found",
        )

    return audit
