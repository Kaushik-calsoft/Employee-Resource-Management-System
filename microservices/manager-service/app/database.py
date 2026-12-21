
import boto3

from app.config import settings

dynamodb = boto3.resource(
    "dynamodb",
    region_name=settings.aws_region,
)

manager_table = dynamodb.Table(settings.manager_table_name)
