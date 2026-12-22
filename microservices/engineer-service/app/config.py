
from pathlib import Path

from dotenv import load_dotenv
from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

# Locate the .env file in the Engineer Service root directory.
ENV_FILE = Path(__file__).resolve().parent.parent / ".env"

# Load environment variables so Boto3 can access AWS credentials.
load_dotenv(dotenv_path=ENV_FILE)


class Settings(BaseSettings):
    service_name: str = "Engineer Service"

    aws_region: str = "ap-south-1"
    engineer_table_name: str = "EngineerTable"
    audit_queue_url: str

    cognito_user_pool_id: str
    cognito_app_client_id: str
    engineer_temporary_password: SecretStr

    internal_service_token: SecretStr

    model_config = SettingsConfigDict(
        env_file=ENV_FILE,
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
