import os

from dotenv import load_dotenv

load_dotenv()


AWS_REGION = os.getenv("AWS_REGION", "ap-south-1")

PROJECT_TABLE_NAME = os.getenv(
    "PROJECT_TABLE_NAME",
    "ProjectTable",
)

MANAGER_SERVICE_URL = os.getenv(
    "MANAGER_SERVICE_URL",
    "http://localhost:8002",
).rstrip("/")