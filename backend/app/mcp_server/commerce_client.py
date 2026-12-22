
import os

import httpx

from backend.app.mcp_server.authentication import (
    authenticated_access_token,
)


COMMERCE_API_BASE_URL = os.getenv(
    "COMMERCE_API_BASE_URL",
    "http://127.0.0.1:8000",
)

COMMERCE_API_TIMEOUT_SECONDS = 15


async def call_commerce_api(
    http_method: str,
    endpoint_path: str,
    query_parameters: dict | None = None,
    request_body: dict | None = None,
) -> dict:
    """Call the Commerce API as the authenticated user."""

    access_token = authenticated_access_token.get()

    if not access_token:
        raise RuntimeError(
            "Authenticated MCP user is required"
        )

    request_headers = {
        "Authorization": f"Bearer {access_token}"
    }

    filtered_query_parameters = {
        parameter_name: parameter_value

        for parameter_name, parameter_value
        in (query_parameters or {}).items()

        if parameter_value is not None
    }

    try:
        async with httpx.AsyncClient(
            base_url=COMMERCE_API_BASE_URL,
            timeout=COMMERCE_API_TIMEOUT_SECONDS,
            headers=request_headers,
        ) as commerce_api_client:

            api_response = await commerce_api_client.request(
                method=http_method,
                url=endpoint_path,
                params=filtered_query_parameters,
                json=request_body,
            )

    except httpx.RequestError:
        raise RuntimeError(
            "Commerce API is currently unavailable"
        ) from None

    if api_response.is_error:

        try:
            error_details = api_response.json().get(
                "detail",
                "Commerce API request failed",
            )

        except ValueError:
            error_details = "Commerce API request failed"

        raise RuntimeError(
            f"Commerce API error "
            f"{api_response.status_code}: "
            f"{error_details}"
        )

    return api_response.json()
