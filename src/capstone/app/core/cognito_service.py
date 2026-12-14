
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


def _create_cognito_user(
    email: str,
    name: str,
    temporary_password: str,
    group_name: str,
):
    if not temporary_password:
        raise ValueError(
            f"Temporary password is not configured for {group_name}"
        )

    try:
        response = cognito_client.admin_create_user(
            UserPoolId=COGNITO_USER_POOL_ID,
            Username=email,
            UserAttributes=[
                {"Name": "email", "Value": email},
                {"Name": "name", "Value": name},
                {"Name": "email_verified", "Value": "true"},
            ],
            TemporaryPassword=temporary_password,
            MessageAction="SUPPRESS",
        )

    except ClientError as error:
        error_code = error.response.get("Error", {}).get("Code")

        if error_code == "UsernameExistsException":
            raise ValueError(
                f"A Cognito user already exists with email: {email}"
            ) from error

        raise

    attributes = {
        item["Name"]: item["Value"]
        for item in response["User"].get("Attributes", [])
    }

    cognito_user_id = attributes.get("sub")

    if not cognito_user_id:
        raise ValueError("Cognito user ID not returned")

    try:
        cognito_client.admin_add_user_to_group(
            UserPoolId=COGNITO_USER_POOL_ID,
            Username=email,
            GroupName=group_name,
        )

    except ClientError:
        try:
            cognito_client.admin_delete_user(
                UserPoolId=COGNITO_USER_POOL_ID,
                Username=email,
            )
        except ClientError:
            pass

        raise

    return cognito_user_id


def create_engineer_cognito_user(email: str, name: str):
    temporary_password = os.getenv("ENGINEER_TEMP_PASSWORD")

    if not temporary_password:
        raise ValueError(
            "ENGINEER_TEMP_PASSWORD is not configured"
        )

    return _create_cognito_user(
        email=email,
        name=name,
        temporary_password=temporary_password,
        group_name="Engineer",
    )


def create_manager_cognito_user(email: str, name: str):
    temporary_password = os.getenv("MANAGER_TEMP_PASSWORD")

    if not temporary_password:
        raise ValueError(
            "MANAGER_TEMP_PASSWORD is not configured"
        )

    return _create_cognito_user(
        email=email,
        name=name,
        temporary_password=temporary_password,
        group_name="ProjectManager",
    )


def delete_cognito_user(cognito_user_id: str):
    """
    Find a Cognito user by their sub and delete their Cognito account.
    """

    response = cognito_client.list_users(
        UserPoolId=COGNITO_USER_POOL_ID,
        Filter=f'sub = "{cognito_user_id}"',
        Limit=2,
    )

    users = response.get("Users", [])

    if not users:
        raise ValueError(
            "No Cognito user found for the supplied Cognito user ID"
        )

    if len(users) > 1:
        raise ValueError(
            "Multiple Cognito users found for the supplied Cognito user ID"
        )

    username = users[0]["Username"]

    cognito_client.admin_delete_user(
        UserPoolId=COGNITO_USER_POOL_ID,
        Username=username,
    )

    return True


def get_project_manager_by_email(email: str):
    response = cognito_client.list_users(
        UserPoolId=COGNITO_USER_POOL_ID,
        Filter=f'email = "{email}"',
        Limit=2,
    )

    users = response.get("Users", [])

    if not users:
        raise ValueError(
            "No Cognito user found with this email"
        )

    if len(users) > 1:
        raise ValueError(
            "Multiple Cognito users found with this email"
        )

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
        if (
            error.response.get("Error", {}).get("Code")
            == "UserNotFoundException"
        ):
            raise ValueError(
                "Cognito user no longer exists"
            ) from error

        raise

    if not any(
        group["GroupName"] == "ProjectManager"
        for group in groups.get("Groups", [])
    ):
        raise ValueError(
            "User does not belong to ProjectManager group"
        )

    attributes = {
        item["Name"]: item["Value"]
        for item in user.get("UserAttributes", [])
    }

    cognito_user_id = attributes.get("sub")

    if not cognito_user_id:
        raise ValueError("Cognito user ID not found")

    return cognito_user_id
