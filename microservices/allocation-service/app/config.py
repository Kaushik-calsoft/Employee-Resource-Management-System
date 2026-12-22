
import os

from dotenv import load_dotenv

load_dotenv()

AWS_REGION = os.getenv(
    "AWS_REGION",
    "ap-south-1",
)

ALLOCATION_TABLE_NAME = os.getenv(
    "ALLOCATION_TABLE_NAME",
    "AllocationTable",
)

PROJECT_SERVICE_URL = os.getenv(
    "PROJECT_SERVICE_URL",
    "http://localhost:8001",
).rstrip("/")

PROJECT_SERVICE_TIMEOUT = float(
    os.getenv("PROJECT_SERVICE_TIMEOUT", "5.0")
)

MANAGER_SERVICE_URL = os.getenv(
    "MANAGER_SERVICE_URL",
    "http://localhost:8002",
).rstrip("/")

MANAGER_SERVICE_TIMEOUT = float(
    os.getenv("MANAGER_SERVICE_TIMEOUT", "5.0")
)

ENGINEER_SERVICE_URL = os.getenv(
    "ENGINEER_SERVICE_URL",
    "http://localhost:8003",
).rstrip("/")

ENGINEER_SERVICE_TIMEOUT = float(
    os.getenv("ENGINEER_SERVICE_TIMEOUT", "5.0")
)

INTERNAL_SERVICE_TOKEN = os.getenv(
    "INTERNAL_SERVICE_TOKEN"
)

if not INTERNAL_SERVICE_TOKEN:
    raise ValueError(
        "INTERNAL_SERVICE_TOKEN is not configured."
    )
