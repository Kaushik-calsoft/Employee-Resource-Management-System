import boto3

from app.config import AWS_REGION, PROJECT_TABLE_NAME

dynamodb = boto3.resource(
    "dynamodb",
    region_name=AWS_REGION,
)

project_table = dynamodb.Table(PROJECT_TABLE_NAME)