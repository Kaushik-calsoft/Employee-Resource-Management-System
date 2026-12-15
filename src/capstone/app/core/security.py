
import jwt
from fastapi import Depends, HTTPException
from fastapi.security import OAuth2AuthorizationCodeBearer

from .jwt_verifier import verify_access_token

cognito_oauth = OAuth2AuthorizationCodeBearer(
    authorizationUrl=(
        "https://ap-south-1h0iqroz0c.auth.ap-south-1.amazoncognito.com"
        "/oauth2/authorize"
    ),
    tokenUrl=(
        "https://ap-south-1h0iqroz0c.auth.ap-south-1.amazoncognito.com"
        "/oauth2/token"
    ),
    scopes={
        "openid": "Access your identity information",
        "email": "Access your email address",
        "phone": "Access your phone number",
    },
)


def get_current_user(token: str = Depends(cognito_oauth)):
    try:
        return verify_access_token(token)

    except jwt.PyJWTError:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired access token",
            headers={"WWW-Authenticate": "Bearer"},
        ) from None


def require_role(allowed_roles: list[str]):
    def role_checker(current_user: dict = Depends(get_current_user)):
        user_groups = current_user.get("cognito:groups", [])

        if not any(role in user_groups for role in allowed_roles):
            raise HTTPException(
                status_code=403,
                detail="You do not have permission to perform this action",
            )

        return current_user

    return role_checker
