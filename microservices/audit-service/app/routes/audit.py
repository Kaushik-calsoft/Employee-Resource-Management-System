
from fastapi import APIRouter, Depends, HTTPException

from app.dependencies import (
    get_audit_table,
    require_admin,
)
from app.services.audit_query_service import (
    get_entity_audit_history,
)

router = APIRouter(
    prefix="/audit",
    tags=["Audit"],
)


@router.get("/{entity_type}/{entity_id}")
def get_audit_history(
    entity_type: str,
    entity_id: str,
    current_user: dict = Depends(require_admin),
    audit_table=Depends(get_audit_table),
):
    entity_type = entity_type.strip()
    entity_id = entity_id.strip()

    if not entity_type or not entity_id:
        raise HTTPException(
            status_code=400,
            detail="Entity type and entity ID cannot be empty.",
        )

    events = get_entity_audit_history(
        audit_table=audit_table,
        entity_type=entity_type,
        entity_id=entity_id,
    )

    return {
        "entity_type": entity_type,
        "entity_id": entity_id,
        "total_events": len(events),
        "events": events,
    }
