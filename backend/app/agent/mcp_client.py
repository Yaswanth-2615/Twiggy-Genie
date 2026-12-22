
import json

from contextlib import asynccontextmanager

import httpx

from mcp import ClientSession
from mcp.client.streamable_http import (
    streamable_http_client,
)

from backend.app.agent.configuration import (
    MCP_SERVER_URL,
    MCP_REQUEST_TIMEOUT_SECONDS,
)


@asynccontextmanager
async def create_authenticated_mcp_session(
    access_token: str,
):
    authentication_headers = {
        "Authorization": f"Bearer {access_token}",
    }

    async with httpx.AsyncClient(
        headers=authentication_headers,
        timeout=MCP_REQUEST_TIMEOUT_SECONDS,
    ) as authenticated_http_client:

        async with streamable_http_client(
            MCP_SERVER_URL,
            http_client=authenticated_http_client,
        ) as (
            incoming_message_stream,
            outgoing_message_stream,
        ):

            async with ClientSession(
                incoming_message_stream,
                outgoing_message_stream,
            ) as mcp_client_session:

                await mcp_client_session.initialize()

                yield mcp_client_session


async def discover_mcp_tools(
    mcp_client_session: ClientSession,
):
    available_tools_response = (
        await mcp_client_session.list_tools()
    )

    return available_tools_response.tools


async def execute_mcp_tool(
    mcp_client_session: ClientSession,
    tool_name: str,
    tool_arguments: dict,
) -> dict:

    tool_execution_response = (
        await mcp_client_session.call_tool(
            tool_name,
            arguments=tool_arguments,
        )
    )

    if tool_execution_response.is_error:
        error_messages = []

        for content_item in tool_execution_response.content:
            if hasattr(content_item, "text"):
                error_messages.append(content_item.text)

        return {
            "success": False,
            "error": " ".join(error_messages),
        }

    structured_result = getattr(
        tool_execution_response,
        "structured_content",
        None,
    )

    if structured_result is not None:
        return {
            "success": True,
            "data": structured_result,
        }

    for content_item in tool_execution_response.content:

        if not hasattr(content_item, "text"):
            continue

        try:
            parsed_tool_result = json.loads(
                content_item.text
            )

            return {
                "success": True,
                "data": parsed_tool_result,
            }

        except json.JSONDecodeError:
            continue

    return {
        "success": False,
        "error": "MCP tool returned an unexpected response.",
    }
