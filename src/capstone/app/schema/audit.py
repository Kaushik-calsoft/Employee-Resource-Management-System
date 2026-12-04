from datetime import datetime
import json

from pydantic import BaseModel, model_validator


class AuditCreate(BaseModel):
    event_id: str
    entity_type: str
    entity_id: str
    actor_id: str
    action: str
    before_summary: str | None = None
    after_summary: str | None = None


class AuditResponse(BaseModel):
    event_id: str
    entity_type: str
    entity_id: str
    actor_id: str
    action: str
    timestamp: datetime
    before_summary: str | None = None
    after_summary: str | None = None

    @model_validator(mode="before")
    @classmethod
    def map_snapshots(cls, data):
        if isinstance(data, dict):
            data = dict(data)

            if data.get("before_summary") is None and data.get("before") is not None:
                data["before_summary"] = data["before"]

            if data.get("after_summary") is None and data.get("after") is not None:
                data["after_summary"] = data["after"]

            for field in ("before_summary", "after_summary"):
                value = data.get(field)

                if isinstance(value, dict):
                    data[field] = json.dumps(value, default=str)

        return data
