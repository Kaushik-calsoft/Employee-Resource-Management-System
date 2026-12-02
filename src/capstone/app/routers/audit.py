from fastapi import APIRouter, HTTPException, status, Depends

from ..schema.audit import (
    AuditCreate,
    AuditResponse
)

from ..core.dependencies import get_audit_repository
from ..services.audit_service import AuditService
from ..core.exceptions import DuplicateResourceError

router = APIRouter()

def get_audit_service(repository = Depends(get_audit_repository)):
    return AuditService(repository)

@router.get("/audit/", response_model= list[AuditResponse])
async def get_all_audits(service: AuditService = Depends(get_audit_service)):
    return await service.get_all()

@router.get("/audit/{event_id}", response_model= AuditResponse)
async def get_by_id(event_id:str, service: AuditService = Depends(get_audit_service)):
    audit = await service.get_by_id(event_id)

    if audit is None:
        raise HTTPException(status_code=404, detail="Audit not found")
    return audit

@router.post("/audit", response_model= AuditResponse, status_code=201)
async def create_audit(audit:AuditCreate, service: AuditService = Depends(get_audit_service)):
    try:
        return await service.create(audit)
    except DuplicateResourceError as exc:
        raise HTTPException(status_code=409, detail=str(exc))from exc
    