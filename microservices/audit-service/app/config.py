
import os

from dotenv import load_dotenv

load_dotenv()


AWS_REGION = os.getenv(
    "AWS_REGION",
    "ap-south-1",
)

AUDIT_TABLE_NAME = os.getenv(
    "AUDIT_TABLE_NAME",
    "AuditTable",
)

AUDIT_QUEUE_URL = os.getenv(
    "AUDIT_QUEUE_URL",
    "",
)

AUDIT_QUEUE_WAIT_TIME = int(
    os.getenv("AUDIT_QUEUE_WAIT_TIME", "20")
)

AUDIT_QUEUE_MAX_MESSAGES = int(
    os.getenv("AUDIT_QUEUE_MAX_MESSAGES", "10")
)

AUDIT_QUEUE_VISIBILITY_TIMEOUT = int(
    os.getenv("AUDIT_QUEUE_VISIBILITY_TIMEOUT", "60")
)
