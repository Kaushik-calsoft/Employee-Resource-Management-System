
import httpx

from app.config import INTERNAL_SERVICE_TOKEN


class ProjectServiceError(Exception):
    pass


class ProjectServiceTimeoutError(ProjectServiceError):
    pass


class ProjectServiceUnavailableError(ProjectServiceError):
    pass


def get_project_by_id(
    client: httpx.Client,
    project_id: str,
):
    url = f"/projects/internal/{project_id}"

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
        raise ProjectServiceTimeoutError(
            "Project Service request timed out."
        ) from exc

    except httpx.RequestError as exc:
        raise ProjectServiceUnavailableError(
            "Project Service is unavailable."
        ) from exc

    except httpx.HTTPStatusError as exc:
        raise ProjectServiceError(
            "Project Service returned an error."
        ) from exc
