
import httpx

from app.config import INTERNAL_SERVICE_TOKEN, MANAGER_SERVICE_URL

INTERNAL_HEADERS = {
    "X-Internal-Service-Token": INTERNAL_SERVICE_TOKEN,
}


class ManagerServiceTimeoutError(RuntimeError):
    """Raised when Manager Service does not respond in time."""


class ManagerServiceUnavailableError(RuntimeError):
    """Raised when Manager Service cannot be reached."""


class ManagerServiceError(RuntimeError):
    """Raised when Manager Service returns an unsuccessful response."""


def _get_manager(client: httpx.Client, url: str):
    """
    Sends an authenticated GET request using the shared HTTP client.

    Returns:
        Manager details if found.
        None if Manager does not exist.
    """

    try:
        response = client.get(
            url,
            headers=INTERNAL_HEADERS,
        )

        if response.status_code == 404:
            return None

        response.raise_for_status()

        return response.json()

    except httpx.TimeoutException as error:
        raise ManagerServiceTimeoutError(
            "Manager Service request timed out."
        ) from error

    except httpx.RequestError as error:
        raise ManagerServiceUnavailableError(
            "Unable to connect to Manager Service."
        ) from error

    except httpx.HTTPStatusError as error:
        raise ManagerServiceError(
            "Manager Service returned an unsuccessful response."
        ) from error


def get_manager_by_cognito_sub(
    client: httpx.Client,
    cognito_sub: str,
):
    """
    Retrieves a Manager using the Cognito user sub.
    """

    url = (
        f"{MANAGER_SERVICE_URL}"
        f"/managers/internal/by-cognito-sub/{cognito_sub}"
    )

    return _get_manager(client, url)


def get_manager_by_id(
    client: httpx.Client,
    manager_id: str,
):
    """
    Retrieves a Manager using manager_id.
    """

    url = f"{MANAGER_SERVICE_URL}/managers/internal/{manager_id}"

    return _get_manager(client, url)
