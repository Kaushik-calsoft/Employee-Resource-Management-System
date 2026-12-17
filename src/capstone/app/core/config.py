import os

COGNITO_REGION = os.getenv(
    "COGNITO_REGION",
    "ap-south-1",
)

COGNITO_USER_POOL_ID = os.getenv(
    "COGNITO_USER_POOL_ID",
    "ap-south-1_h0iqroz0c",
)

COGNITO_APP_CLIENT_ID = os.getenv(
    "COGNITO_APP_CLIENT_ID",
    "3k36inphvan4v6j8udhl5k0d40",
)

COGNITO_ISSUER = (
    f"https://cognito-idp.{COGNITO_REGION}.amazonaws.com/"
    f"{COGNITO_USER_POOL_ID}"
)

COGNITO_JWKS_URL = (
    f"{COGNITO_ISSUER}/.well-known/jwks.json"
)