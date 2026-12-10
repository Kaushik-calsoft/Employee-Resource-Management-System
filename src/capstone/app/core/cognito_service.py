
import boto3
from dotenv import load_dotenv
from pathlib import Path
from botocore.exceptions import ClientError
import os

from .config import COGNITO_REGION, COGNITO_USER_POOL_ID

env_path = Path(__file__).resolve().parent / ".env"
load_dotenv(env_path)

cognito_client = boto3.client(
    "cognito-idp",
    region_name=COGNITO_REGION,
)


def create_engineer_cognito_user(email: str, name: str):
    temporary_password = os.getenv("ENGINEER_TEMP_PASSWORD")

    if not temporary_password:
        raise ValueError("ENGINEER_TEMP_PASSWORD is not configured")

    print(
    f"ENGINEER_TEMP_PASSWORD available: {bool(temporary_password)}"
)

    response = cognito_client.admin_create_user(
        UserPoolId=COGNITO_USER_POOL_ID,
        Username=email,
        UserAttributes=[
            {"Name": "email", "Value": email},
            {"Name": "name", "Value": name},
        ],
        TemporaryPassword=temporary_password,
        MessageAction="SUPPRESS",
    )

    attributes = {
        item["Name"]: item["Value"]
        for item in response["User"].get("Attributes", [])
    }

    cognito_user_id = attributes.get("sub")

    if not cognito_user_id:
        raise ValueError("Cognito user ID not returned")

    return cognito_user_id

def get_project_manager_by_email(email: str):
    response = cognito_client.list_users(
        UserPoolId=COGNITO_USER_POOL_ID,
        Filter=f'email = "{email}"',
        Limit=2,
    )

    users = response.get("Users", [])

    if not users:
        raise ValueError("No Cognito user found with this email")

    if len(users) > 1:
        raise ValueError("Multiple Cognito users found with this email")

    username = users[0]["Username"]

    try:
        user = cognito_client.admin_get_user(
            UserPoolId=COGNITO_USER_POOL_ID,
            Username=username,
        )

        groups = cognito_client.admin_list_groups_for_user(
            UserPoolId=COGNITO_USER_POOL_ID,
            Username=username,
        )

    except ClientError as error:
        if error.response.get("Error", {}).get("Code") == "UserNotFoundException":
            raise ValueError("Cognito user no longer exists") from error
        raise

    if not any(
        group["GroupName"] == "ProjectManager"
        for group in groups.get("Groups", [])
    ):
        raise ValueError("User does not belong to ProjectManager group")

    attributes = {
        item["Name"]: item["Value"]
        for item in user.get("UserAttributes", [])
    }

    cognito_user_id = attributes.get("sub")

    if not cognito_user_id:
        raise ValueError("Cognito user ID not found")

    return cognito_user_id
