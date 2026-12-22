
import json
import logging

from pydantic import ValidationError

from app.config import (
    AUDIT_QUEUE_MAX_MESSAGES,
    AUDIT_QUEUE_URL,
    AUDIT_QUEUE_VISIBILITY_TIMEOUT,
    AUDIT_QUEUE_WAIT_TIME,
)
from app.dependencies import get_audit_table, get_sqs_client
from app.models import AuditEvent
from app.services.audit_service import save_audit_event


logger = logging.getLogger(__name__)


def process_sqs_message(message):
    body = json.loads(message["Body"])

    audit_event = AuditEvent.model_validate(body)

    audit_table = get_audit_table()

    return save_audit_event(
        audit_table,
        audit_event,
    )


def consume_audit_messages():
    if not AUDIT_QUEUE_URL:
        raise ValueError("AUDIT_QUEUE_URL is not configured.")

    sqs_client = get_sqs_client()

    response = sqs_client.receive_message(
        QueueUrl=AUDIT_QUEUE_URL,
        MaxNumberOfMessages=AUDIT_QUEUE_MAX_MESSAGES,
        WaitTimeSeconds=AUDIT_QUEUE_WAIT_TIME,
        VisibilityTimeout=AUDIT_QUEUE_VISIBILITY_TIMEOUT,
        AttributeNames=["ApproximateReceiveCount"],
    )

    messages = response.get("Messages", [])

    for message in messages:
        message_id = message.get("MessageId", "unknown")

        receive_count = message.get(
            "Attributes", {}
        ).get(
            "ApproximateReceiveCount",
            "unknown",
        )

        # Step 1: Process and persist the audit event.
        try:
            result = process_sqs_message(message)

        except (json.JSONDecodeError, ValidationError):
            logger.exception(
                "Invalid audit message. "
                "Message ID: %s, Receive count: %s. "
                "Message will remain in queue for retry and DLQ handling.",
                message_id,
                receive_count,
            )
            continue

        except Exception:
            logger.exception(
                "Failed to persist audit event. "
                "Message ID: %s, Receive count: %s. "
                "Message will remain in queue for retry and DLQ handling.",
                message_id,
                receive_count,
            )
            continue

        # Step 2: Delete the message only after successful persistence
        # or confirmation that the event is already stored.
        try:
            sqs_client.delete_message(
                QueueUrl=AUDIT_QUEUE_URL,
                ReceiptHandle=message["ReceiptHandle"],
            )

        except Exception:
            logger.exception(
                "Audit event was persisted, but SQS message deletion failed. "
                "The message may be delivered again. "
                "Event ID: %s, Message ID: %s, Receive count: %s",
                result["event_id"],
                message_id,
                receive_count,
            )
            continue

        logger.info(
            "Audit message processed successfully. "
            "Status: %s, Event ID: %s, Message ID: %s, Receive count: %s",
            result["status"],
            result["event_id"],
            message_id,
            receive_count,
        )

    return len(messages)
