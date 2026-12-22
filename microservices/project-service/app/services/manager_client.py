
import httpx

from app.config import MANAGER_SERVICE_URL

TIMEOUT = 5.0


class ManagerServiceTimeoutError(RuntimeError):
    """Raised when Manager Service does not respond in time."""


class ManagerServiceUnavailableError(RuntimeError):
    """Raised when Manager Service cannot be reached."""


class ManagerServiceError(RuntimeError):
    """Raised when Manager Service returns an unsuccessful response."""


def _get_manager(url: str):
    """
    Sends a GET request to Manager Service.

    Returns:
        Manager details if found.
        None if Manager does not exist.
    """

    try:
        response = httpx.get(
            url,
            timeout=TIMEOUT,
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


def get_manager_by_cognito_sub(cognito_sub: str):
    """
    Retrieves a Manager using the Cognito user sub.
    """

    url = (
        f"{MANAGER_SERVICE_URL}"
        f"/managers/by-cognito-sub/{cognito_sub}"
    )

    return _get_manager(url)


def get_manager_by_id(manager_id: str):
    """
    Retrieves a Manager using manager_id.

    Used to validate that a Manager exists.
    """

    url = f"{MANAGER_SERVICE_URL}/managers/{manager_id}"

    return _get_manager(url)
