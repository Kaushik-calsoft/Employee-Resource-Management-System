
import json
import logging
import uuid
from datetime import UTC, date, datetime
from decimal import Decimal

import boto3

from app.config import settings

logger = logging.getLogger(__name__)

sqs_client = boto3.client(
    "sqs",
    region_name=settings.aws_region,
)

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
    """Remove sensitive fields recursively before publishing audit data."""
    if isinstance(data, dict):
        sanitized = {}

        for key, value in data.items():
            normalized_key = key.lower()

            if any(keyword in normalized_key for keyword in SENSITIVE_KEYWORDS):
                continue

            sanitized[key] = sanitize_audit_data(value)

        return sanitized

    if isinstance(data, list):
        return [sanitize_audit_data(item) for item in data]

    return data


def json_serializer(value):
    """Convert DynamoDB and date values into JSON-compatible values."""
    if isinstance(value, Decimal):
        if value % 1 == 0:
            return int(value)
        return float(value)

    if isinstance(value, (datetime, date)):
        return value.isoformat()

    raise TypeError(
        f"Object of type {type(value).__name__} is not JSON serializable"
    )


def publish_engineer_audit_event(
    action,
    engineer_id,
    current_user,
    before=None,
    after=None,
):
    """Publish an Engineer Service audit event to the shared SQS queue."""

    if not settings.audit_queue_url:
        raise ValueError("AUDIT_QUEUE_URL is not configured.")

    groups = current_user.get("groups", [])

    actor_role = next(
        (
            role
            for role in ("Admin", "ProjectManager", "Engineer")
            if role in groups
        ),
        "Unknown",
    )

    event = {
        "event_id": str(uuid.uuid4()),
        "source_service": "engineer-service",
        "actor_id": current_user["sub"],
        "actor_role": actor_role,
        "action": action,
        "entity_type": "Engineer",
        "entity_id": engineer_id,
        "timestamp": datetime.now(UTC).isoformat(),
    }

    if action == "CREATE":
        event["details"] = {
            "created_data": sanitize_audit_data(after or {})
        }

    elif action == "UPDATE":
        event["changes"] = {
            "before": sanitize_audit_data(before or {}),
            "after": sanitize_audit_data(after or {}),
        }

    elif action == "DELETE":
        event["details"] = {
            "deleted_data": sanitize_audit_data(before or {})
        }

    else:
        raise ValueError(f"Unsupported audit action: {action}")

    message_body = json.dumps(
        event,
        default=json_serializer,
    )

    response = sqs_client.send_message(
        QueueUrl=settings.audit_queue_url,
        MessageBody=message_body,
    )

    logger.info(
        "Published Engineer audit event: event_id=%s, action=%s, message_id=%s",
        event["event_id"],
        action,
        response.get("MessageId"),
    )

    return event
