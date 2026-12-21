
import httpx

from app.config import INTERNAL_SERVICE_TOKEN


class ManagerServiceError(Exception):
    pass


class ManagerServiceTimeoutError(ManagerServiceError):
    pass


class ManagerServiceUnavailableError(ManagerServiceError):
    pass


def get_manager_by_cognito_sub(
    client: httpx.Client,
    cognito_sub: str,
):
    url = f"/managers/internal/by-cognito-sub/{cognito_sub}"

    headers = {
        "X-Internal-Service-Token": INTERNAL_SERVICE_TOKEN,
    }

    try:
        response = client.get(
            url,
            headers=headers,
        )

        if response.status_code == 404:
            return None

        response.raise_for_status()

        return response.json()

    except httpx.TimeoutException as exc:
        raise ManagerServiceTimeoutError(
            "Manager Service request timed out."
        ) from exc

    except httpx.RequestError as exc:
        raise ManagerServiceUnavailableError(
            "Manager Service is unavailable."
        ) from exc

    except httpx.HTTPStatusError as exc:
        raise ManagerServiceError(
            "Manager Service returned an error."
        ) from exc
