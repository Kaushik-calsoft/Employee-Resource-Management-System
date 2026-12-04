from contextlib import asynccontextmanager
import aioboto3
from dotenv import load_dotenv
from pathlib import Path

env_path = Path(__file__).resolve().parent.parent / ".env"
load_dotenv(env_path)


@asynccontextmanager
async def dynamodb_lifespan(app):
    session = aioboto3.Session()

    async with session.resource(
        "dynamodb",
        region_name="ap-south-1"
    ) as dynamodb:

        app.state.dynamodb = dynamodb
        app.state.table = await dynamodb.Table("EmployeeResourceManagement")

        yield