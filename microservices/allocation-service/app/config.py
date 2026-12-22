
from pathlib import Path

from dotenv import load_dotenv
from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

# Locate the .env file in the Allocation Service root directory.
ENV_FILE = Path(__file__).resolve().parent.parent / ".env"

# Load environment variables for local AWS access.
load_dotenv(dotenv_path=ENV_FILE)


class Settings(BaseSettings):
    service_name: str = "Allocation Service"

    aws_region: str = "ap-south-1"
    allocation_table_name: str = "AllocationTable"
    audit_queue_url: str

    project_service_url: str = "http://localhost:8001"
    project_service_timeout: float = 5.0

    manager_service_url: str = "http://localhost:8002"
    manager_service_timeout: float = 5.0

    engineer_service_url: str = "http://localhost:8003"
    engineer_service_timeout: float = 5.0

    internal_service_token: SecretStr

    model_config = SettingsConfigDict(
        env_file=ENV_FILE,
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()


# Compatibility aliases for existing service imports.
AWS_REGION = settings.aws_region
ALLOCATION_TABLE_NAME = settings.allocation_table_name
AUDIT_QUEUE_URL = settings.audit_queue_url

PROJECT_SERVICE_URL = settings.project_service_url.rstrip("/")
PROJECT_SERVICE_TIMEOUT = settings.project_service_timeout

MANAGER_SERVICE_URL = settings.manager_service_url.rstrip("/")
MANAGER_SERVICE_TIMEOUT = settings.manager_service_timeout

ENGINEER_SERVICE_URL = settings.engineer_service_url.rstrip("/")
ENGINEER_SERVICE_TIMEOUT = settings.engineer_service_timeout

INTERNAL_SERVICE_TOKEN = settings.internal_service_token.get_secret_value()
