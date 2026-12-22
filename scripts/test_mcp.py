
import asyncio
import json

import httpx

from mcp import ClientSession
from mcp.client.streamable_http import (
    streamable_http_client,
)


COMMERCE_API_BASE_URL = "http://127.0.0.1:8000"

MCP_SERVER_URL = (
    f"{COMMERCE_API_BASE_URL}/mcp"
)


REQUIRED_MCP_TOOLS = {
    "search_restaurants",
    "get_menu",
    "add_to_cart",
    "view_cart",
    "preview_order",
    "place_order",
    "track_order",
    "cancel_order",
}


async def create_evaluation_token():
    """Create a fresh evaluation user."""

    evaluation_user_profile = {
        "diet": "veg",
        "allergens": ["peanut"],
        "city": "Hyderabad",
        "budget": 500,
    }

    async with httpx.AsyncClient() as api_client:

        token_response = await api_client.post(
            f"{COMMERCE_API_BASE_URL}/api/eval/token",
            json={
                "profile": evaluation_user_profile
            },
        )

        token_response.raise_for_status()

        return token_response.json()["token"]


async def test_mcp_server():
    """Connect to the MCP server and discover tools."""

    access_token = await create_evaluation_token()

    authentication_headers = {
        "Authorization": f"Bearer {access_token}"
    }

    async with httpx.AsyncClient(
        headers=authentication_headers,
        timeout=30,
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

                print("MCP connection successful")

                available_tools_response = (
                    await mcp_client_session.list_tools()
                )

                discovered_tool_names = {
                    available_tool.name

                    for available_tool
                    in available_tools_response.tools
                }

                print("\nAvailable MCP tools:")

                for tool_name in sorted(
                    discovered_tool_names
                ):
                    print(f" - {tool_name}")

                missing_tool_names = (
                    REQUIRED_MCP_TOOLS
                    - discovered_tool_names
                )

                assert not missing_tool_names, (
                    f"Missing tools: {missing_tool_names}"
                )

                print("\nAll required MCP tools found")

                restaurant_search_response = (
                    await mcp_client_session.call_tool(
                        "search_restaurants",
                        arguments={
                            "maximum_dish_price": 300,
                            "maximum_results": 3,
                        },
                    )
                )

                assert not restaurant_search_response.is_error, (
                    restaurant_search_response.model_dump_json()
                )

                print("\nRestaurant search successful")

                print(json.dumps(
                    restaurant_search_response.model_dump(
                        mode="json"
                    ),
                    indent=2,
                ))

                cart_response = (
                    await mcp_client_session.call_tool(
                        "view_cart",
                        arguments={},
                    )
                )

                assert not cart_response.is_error, (
                    cart_response.model_dump_json()
                )

                print("\nCart retrieval successful")

                print(json.dumps(
                    cart_response.model_dump(
                        mode="json"
                    ),
                    indent=2,
                ))

                print("\nMCP smoke tests passed")


if __name__ == "__main__":
    asyncio.run(test_mcp_server())
