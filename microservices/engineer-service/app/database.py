
import boto3

from app.config import settings


dynamodb = boto3.resource(
    "dynamodb",
    region_name=settings.aws_region,
)

engineer_table = dynamodb.Table(settings.engineer_table_name)
