
import httpx

from app.config import INTERNAL_SERVICE_TOKEN


class EngineerServiceError(Exception):
    pass


class EngineerServiceTimeoutError(EngineerServiceError):
    pass


class EngineerServiceUnavailableError(EngineerServiceError):
    pass


class EngineerNotFoundError(EngineerServiceError):
    pass


class EngineerInactiveError(EngineerServiceError):
    pass


def validate_engineer(
    client: httpx.Client,
    engineer_id: str,
):
    url = f"/engineers/internal/{engineer_id}/validate"

    headers = {
        "X-Internal-Service-Token": INTERNAL_SERVICE_TOKEN,
    }

    try:
        response = client.get(
            url,
            headers=headers,
        )

        if response.status_code == 404:
            raise EngineerNotFoundError(
                "Engineer not found."
            )

        if response.status_code == 409:
            raise EngineerInactiveError(
                "Engineer is inactive and cannot be allocated."
            )

        response.raise_for_status()

        return response.json()

    except httpx.TimeoutException as exc:
        raise EngineerServiceTimeoutError(
            "Engineer Service request timed out."
        ) from exc

    except httpx.RequestError as exc:
        raise EngineerServiceUnavailableError(
            "Engineer Service is unavailable."
        ) from exc

    except httpx.HTTPStatusError as exc:
        raise EngineerServiceError(
            "Engineer Service returned an error."
        ) from exc


def get_engineer_by_cognito_sub(
    client: httpx.Client,
    cognito_sub: str,
):
    url = f"/engineers/internal/by-cognito-sub/{cognito_sub}"

    headers = {
        "X-Internal-Service-Token": INTERNAL_SERVICE_TOKEN,
    }

    try:
        response = client.get(
            url,
            headers=headers,
        )

        if response.status_code == 404:
            raise EngineerNotFoundError(
                "Engineer not found."
            )

        response.raise_for_status()

        return response.json()

    except httpx.TimeoutException as exc:
        raise EngineerServiceTimeoutError(
            "Engineer Service request timed out."
        ) from exc

    except httpx.RequestError as exc:
        raise EngineerServiceUnavailableError(
            "Engineer Service is unavailable."
        ) from exc

    except httpx.HTTPStatusError as exc:
        raise EngineerServiceError(
            "Engineer Service returned an error."
        ) from exc
