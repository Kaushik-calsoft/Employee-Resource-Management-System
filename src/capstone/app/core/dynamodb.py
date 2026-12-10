
import os
from contextlib import asynccontextmanager
from pathlib import Path

import aioboto3
from dotenv import load_dotenv


# Load .env for local development.
# In ECS, configuration comes from environment variables.
env_path = Path(__file__).resolve().parents[1] / ".env"
load_dotenv(env_path)

AWS_REGION = os.getenv("AWS_REGION", "ap-south-1")

DYNAMODB_TABLE_NAME = os.getenv(
    "DYNAMODB_TABLE_NAME",
    "EmployeeResourceManagement",
)


@asynccontextmanager
async def dynamodb_lifespan(app):
    session = aioboto3.Session()

    async with session.resource(
        "dynamodb",
        region_name=AWS_REGION,
    ) as dynamodb:

        app.state.dynamodb = dynamodb

        app.state.table = await dynamodb.Table(
            DYNAMODB_TABLE_NAME
        )

        yield
