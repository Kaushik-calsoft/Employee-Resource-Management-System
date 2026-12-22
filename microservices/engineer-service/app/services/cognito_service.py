
import contextlib

import boto3

from app.config import settings

# Cognito configuration
cognito_client = boto3.client(
    "cognito-idp",
    region_name=settings.aws_region,
)

ENGINEER_GROUP_NAME = "Engineer"


def create_engineer_cognito_user(email: str):
    """
    Creates an engineer account in the shared Cognito User Pool.

    - Uses the configured temporary password.
    - Suppresses the Cognito invitation email.
    - Retrieves the Cognito sub.
    - Adds the user to the Engineer group.
    - Cleans up the Cognito account if provisioning fails.
    """

    response = cognito_client.admin_create_user(
        UserPoolId=settings.cognito_user_pool_id,
        Username=email,
        UserAttributes=[
            {
                "Name": "email",
                "Value": email,
            },
        ],
        TemporaryPassword=(
            settings.engineer_temporary_password.get_secret_value()
        ),
        MessageAction="SUPPRESS",
    )

    cognito_user = response["User"]
    username = cognito_user["Username"]

    try:
        # Retrieve the Cognito sub from the creation response.
        user_sub = next(
            (
                attribute["Value"]
                for attribute in cognito_user.get("Attributes", [])
                if attribute["Name"] == "sub"
            ),
            None,
        )

        # Fallback: retrieve the user directly from Cognito.
        if not user_sub:
            user_details = cognito_client.admin_get_user(
                UserPoolId=settings.cognito_user_pool_id,
                Username=username,
            )

            user_sub = next(
                (
                    attribute["Value"]
                    for attribute in user_details.get("UserAttributes", [])
                    if attribute["Name"] == "sub"
                ),
                None,
            )

        if not user_sub:
            raise RuntimeError(
                "Cognito user was created, but its sub could not be retrieved."
            )

        # Add the user to the Engineer group.
        cognito_client.admin_add_user_to_group(
            UserPoolId=settings.cognito_user_pool_id,
            Username=username,
            GroupName=ENGINEER_GROUP_NAME,
        )

    except Exception:
        # Clean up the Cognito account if provisioning fails.
        with contextlib.suppress(Exception):
            cognito_client.admin_delete_user(
                UserPoolId=settings.cognito_user_pool_id,
                Username=username,
            )

        raise

    return {
        "username": username,
        "user_sub": user_sub,
        "status": cognito_user["UserStatus"],
    }


def delete_engineer_cognito_user(cognito_sub: str):
    """
    Deletes a Cognito account using its sub.
    """

    response = cognito_client.list_users(
        UserPoolId=settings.cognito_user_pool_id,
        Filter=f'sub = "{cognito_sub}"',
        Limit=2,
    )

    users = response.get("Users", [])

    if not users:
        raise ValueError("Cognito user not found.")

    if len(users) > 1:
        raise RuntimeError(
            "Multiple Cognito users found for the same sub."
        )

    username = users[0]["Username"]

    cognito_client.admin_delete_user(
        UserPoolId=settings.cognito_user_pool_id,
        Username=username,
    )
