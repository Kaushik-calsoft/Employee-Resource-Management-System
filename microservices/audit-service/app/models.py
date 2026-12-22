
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

SENSITIVE_KEYWORDS = {
    "password",
    "token",
    "secret",
    "credential",
    "authorization",
    "access_key",
    "refresh_token",
    "api_key",
    "private_key",
    "client_secret",
    "session",
}


def sanitize_audit_data(data):
    """
    Recursively remove sensitive fields from audit data.
    Handles nested dictionaries and lists.
    """
    if isinstance(data, dict):
        sanitized = {}

        for key, value in data.items():
            normalized_key = str(key).lower().replace("-", "_")

            if any(
                keyword in normalized_key
                for keyword in SENSITIVE_KEYWORDS
            ):
                continue

            sanitized[key] = sanitize_audit_data(value)

        return sanitized

    if isinstance(data, list):
        return [
            sanitize_audit_data(item)
            for item in data
        ]

    return data


class AuditChanges(BaseModel):
    model_config = ConfigDict(extra="forbid")

    before: dict[str, Any] = Field(default_factory=dict)
    after: dict[str, Any] = Field(default_factory=dict)


class AuditEvent(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    event_id: str = Field(min_length=1)
    source_service: str = Field(min_length=1)

    actor_id: str = Field(min_length=1)
    actor_role: str = Field(min_length=1)

    action: Literal["CREATE", "UPDATE", "DELETE"]

    entity_type: str = Field(min_length=1)
    entity_id: str = Field(min_length=1)

    timestamp: datetime

    changes: AuditChanges | None = None

    details: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="before")
    @classmethod
    def sanitize_sensitive_data(cls, data):
        if not isinstance(data, dict):
            return data

        sanitized_data = data.copy()

        if "details" in sanitized_data:
            sanitized_data["details"] = sanitize_audit_data(
                sanitized_data["details"]
            )

        if "changes" in sanitized_data:
            sanitized_data["changes"] = sanitize_audit_data(
                sanitized_data["changes"]
            )

        return sanitized_data

    @model_validator(mode="after")
    def validate_audit_event(self):
        if (
            self.timestamp.tzinfo is None
            or self.timestamp.utcoffset() is None
        ):
            raise ValueError(
                "Audit timestamp must include timezone information"
            )

        if self.action == "UPDATE" and self.changes is None:
            raise ValueError(
                "Before and after values are required for UPDATE events"
            )

        return self


class AuditResponse(AuditEvent):
    pass
