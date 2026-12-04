import jwt
from jwt import PyJWKClient

from .config import (
    COGNITO_ISSUER,
    COGNITO_JWKS_URL,
    COGNITO_APP_CLIENT_ID,
)


jwks_client = PyJWKClient(COGNITO_JWKS_URL)


def verify_access_token(token: str) -> dict:
    signing_key = jwks_client.get_signing_key_from_jwt(token)

    payload = jwt.decode(
        token,
        signing_key.key,
        algorithms=["RS256"],
        issuer=COGNITO_ISSUER,
        options={
            "verify_signature": True,
            "verify_exp": True,
            "verify_iss": True,
            "verify_aud": False,
        },
    )

    if payload.get("token_use") != "access":
        raise jwt.InvalidTokenError("Access token required")

    if payload.get("client_id") != COGNITO_APP_CLIENT_ID:
        raise jwt.InvalidTokenError("Invalid app client")

    return payload
