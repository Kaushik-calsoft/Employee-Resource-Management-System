
from decimal import Decimal

from botocore.exceptions import ClientError

from app.models import AuditEvent


def convert_floats_to_decimal(value):
    """
    Convert Python floats to Decimal because DynamoDB
    does not support native Python float values.
    """
    if isinstance(value, float):
        return Decimal(str(value))

    if isinstance(value, dict):
        return {
            key: convert_floats_to_decimal(item)
            for key, item in value.items()
        }

    if isinstance(value, list):
        return [
            convert_floats_to_decimal(item)
            for item in value
        ]

    return value


def save_audit_event(audit_table, audit_event: AuditEvent):
    event_data = audit_event.model_dump(mode="json")

    event_data["entity_key"] = (
        f"{audit_event.entity_type.upper()}#"
        f"{audit_event.entity_id}"
    )

    event_data["event_timestamp"] = (
        audit_event.timestamp.isoformat()
    )

    event_data = convert_floats_to_decimal(event_data)

    try:
        audit_table.put_item(
            Item=event_data,
            ConditionExpression="attribute_not_exists(event_id)",
        )

        return {
            "status": "saved",
            "event_id": audit_event.event_id,
        }

    except ClientError as exc:
        error_code = exc.response.get(
            "Error", {}
        ).get("Code")

        if error_code == "ConditionalCheckFailedException":
            return {
                "status": "duplicate",
                "event_id": audit_event.event_id,
            }

        raise
