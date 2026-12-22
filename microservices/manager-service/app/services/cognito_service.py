
import boto3

from app.config import settings

cognito_client = boto3.client(
    "cognito-idp",
    region_name=settings.aws_region,
)


def create_manager_cognito_user(email: str, name: str) -> str:
    temporary_password = settings.manager_temporary_password.get_secret_value()

    if not temporary_password:
        raise ValueError("Manager temporary password is not configured")

    response = cognito_client.admin_create_user(
        UserPoolId=settings.cognito_user_pool_id,
        Username=email,
        UserAttributes=[
            {"Name": "email", "Value": email},
            {"Name": "name", "Value": name},
            {"Name": "email_verified", "Value": "true"},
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
        raise ValueError("Cognito user ID was not returned")

    try:
        cognito_client.admin_add_user_to_group(
            UserPoolId=settings.cognito_user_pool_id,
            Username=email,
            GroupName="ProjectManager",
        )
    except Exception:
        # Clean up the Cognito account if group assignment fails.
        cognito_client.admin_delete_user(
            UserPoolId=settings.cognito_user_pool_id,
            Username=email,
        )
        raise

    return cognito_user_id


def delete_cognito_user(cognito_user_id: str) -> None:
    response = cognito_client.list_users(
        UserPoolId=settings.cognito_user_pool_id,
        Filter=f'sub = "{cognito_user_id}"',
        Limit=2,
    )

    users = response.get("Users", [])

    if not users:
        raise ValueError("No Cognito user found for the supplied user ID")

    if len(users) > 1:
        raise ValueError("Multiple Cognito users found for the supplied user ID")

    cognito_client.admin_delete_user(
        UserPoolId=settings.cognito_user_pool_id,
        Username=users[0]["Username"],
    )
    