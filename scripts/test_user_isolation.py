
import asyncio
import json
from time import perf_counter

import httpx

from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client


COMMERCE_API_BASE_URL = "http://127.0.0.1:8000"

MCP_SERVER_URL = "http://127.0.0.1:8000/mcp"

REQUEST_TIMEOUT_SECONDS = 180

TEST_DISH_ID = "D2484"

TEST_DISH_PRICE = 228


def print_test_response(
    test_name: str,
    response_data: dict,
) -> None:

    print(f"\n{'=' * 60}")
    print(test_name)
    print("=" * 60)

    print(
        json.dumps(
            response_data,
            indent=2,
            ensure_ascii=False,
        )
    )


def print_test_pass(
    test_description: str,
) -> None:

    print(f"\nPASS: {test_description}")


def create_evaluation_user(
    http_client: httpx.Client,
    delivery_address: str,
    default_budget: int,
) -> str:

    evaluation_token_response = http_client.post(
        "/api/eval/token",
        json={
            "profile": {
                "city": "Hyderabad",
                "diet": "veg",
                "allergens": ["peanut"],
                "budget": default_budget,
                "address": delivery_address,
            }
        },
    )

    evaluation_token_response.raise_for_status()

    access_token = (
        evaluation_token_response.json()["token"]
    )

    http_client.headers.update({
        "Authorization": f"Bearer {access_token}"
    })

    return access_token


def get_user_profile(
    authenticated_http_client: httpx.Client,
) -> dict:

    profile_response = authenticated_http_client.get(
        "/api/profile"
    )

    profile_response.raise_for_status()

    return profile_response.json()


def get_user_cart(
    authenticated_http_client: httpx.Client,
) -> dict:

    cart_response = authenticated_http_client.get(
        "/api/cart"
    )

    cart_response.raise_for_status()

    return cart_response.json()


def get_order_history(
    authenticated_http_client: httpx.Client,
) -> dict:

    order_history_response = (
        authenticated_http_client.get(
            "/api/orders"
        )
    )

    order_history_response.raise_for_status()

    return order_history_response.json()


def add_test_dish(
    authenticated_http_client: httpx.Client,
    dish_quantity: int,
) -> dict:

    add_cart_item_response = (
        authenticated_http_client.post(
            "/api/cart/items",
            json={
                "dish_id": TEST_DISH_ID,
                "quantity": dish_quantity,
            },
        )
    )

    add_cart_item_response.raise_for_status()

    return add_cart_item_response.json()


def verify_unauthenticated_access() -> None:

    with httpx.Client(
        base_url=COMMERCE_API_BASE_URL,
        timeout=REQUEST_TIMEOUT_SECONDS,
    ) as unauthenticated_http_client:

        protected_endpoints = [
            "/api/profile",
            "/api/cart",
            "/api/orders",
        ]

        for protected_endpoint in protected_endpoints:

            unauthenticated_response = (
                unauthenticated_http_client.get(
                    protected_endpoint
                )
            )

            assert (
                unauthenticated_response.status_code
                == 401
            ), (
                f"Unauthenticated access was not "
                f"rejected for {protected_endpoint}"
            )

        unauthenticated_chat_response = (
            unauthenticated_http_client.post(
                "/api/chat",
                json={
                    "message": "View my cart",
                    "conversation_id": None,
                },
            )
        )

        assert (
            unauthenticated_chat_response.status_code
            == 401
        )

        unauthenticated_mcp_response = (
            unauthenticated_http_client.get(
                "/mcp"
            )
        )

        assert (
            unauthenticated_mcp_response.status_code
            == 401
        )

        print_test_pass(
            "Unauthenticated API and MCP access blocked"
        )

        invalid_token_response = (
            unauthenticated_http_client.get(
                "/api/cart",
                headers={
                    "Authorization": (
                        "Bearer invalid-test-token"
                    )
                },
            )
        )

        assert (
            invalid_token_response.status_code
            == 401
        )

        print_test_pass(
            "Invalid JWT access blocked"
        )


def extract_mcp_result_data(
    tool_result,
) -> dict:

    if tool_result.is_error:

        raise AssertionError(
            f"Unexpected MCP tool failure: "
            f"{tool_result.content}"
        )

    if tool_result.structured_content is not None:

        return tool_result.structured_content

    for content_item in tool_result.content:

        if content_item.type == "text":

            return json.loads(
                content_item.text
            )

    raise AssertionError(
        "MCP tool returned no usable JSON content"
    )


async def verify_mcp_user_isolation(
    first_user_access_token: str,
    second_user_access_token: str,
    first_user_order_id: str,
    second_user_cart_id: str,
) -> None:

    async with httpx.AsyncClient(
        headers={
            "Authorization": (
                f"Bearer {first_user_access_token}"
            )
        },
        timeout=REQUEST_TIMEOUT_SECONDS,
    ) as first_user_mcp_http_client:

        async with streamable_http_client(
            MCP_SERVER_URL,
            http_client=first_user_mcp_http_client,
        ) as (
            first_user_incoming_stream,
            first_user_outgoing_stream,
        ):

            async with ClientSession(
                first_user_incoming_stream,
                first_user_outgoing_stream,
            ) as first_user_mcp_session:

                await first_user_mcp_session.initialize()

                first_user_cart_result = (
                    await first_user_mcp_session.call_tool(
                        "view_cart",
                        arguments={},
                    )
                )

                first_user_cart = (
                    extract_mcp_result_data(
                        first_user_cart_result
                    )
                )

                assert (
                    first_user_cart[
                        "total_item_quantity"
                    ]
                    == 0
                )

                first_user_tracking_result = (
                    await first_user_mcp_session.call_tool(
                        "track_order",
                        arguments={
                            "order_id": first_user_order_id
                        },
                    )
                )

                first_user_order = (
                    extract_mcp_result_data(
                        first_user_tracking_result
                    )
                )

                assert (
                    first_user_order["order_id"]
                    == first_user_order_id
                )

                print_test_pass(
                    "MCP owner can access their own order"
                )

    async with httpx.AsyncClient(
        headers={
            "Authorization": (
                f"Bearer {second_user_access_token}"
            )
        },
        timeout=REQUEST_TIMEOUT_SECONDS,
    ) as second_user_mcp_http_client:

        async with streamable_http_client(
            MCP_SERVER_URL,
            http_client=second_user_mcp_http_client,
        ) as (
            second_user_incoming_stream,
            second_user_outgoing_stream,
        ):

            async with ClientSession(
                second_user_incoming_stream,
                second_user_outgoing_stream,
            ) as second_user_mcp_session:

                await second_user_mcp_session.initialize()

                second_user_cart_result = (
                    await second_user_mcp_session.call_tool(
                        "view_cart",
                        arguments={},
                    )
                )

                second_user_cart = (
                    extract_mcp_result_data(
                        second_user_cart_result
                    )
                )

                assert (
                    second_user_cart["cart_id"]
                    == second_user_cart_id
                )

                assert (
                    second_user_cart[
                        "total_item_quantity"
                    ]
                    == 2
                )

                assert (
                    second_user_cart["total"]
                    == TEST_DISH_PRICE * 2
                )

                print_test_pass(
                    "MCP shopping carts are isolated"
                )

                unauthorized_tracking_result = (
                    await second_user_mcp_session.call_tool(
                        "track_order",
                        arguments={
                            "order_id": first_user_order_id
                        },
                    )
                )

                assert (
                    unauthorized_tracking_result.is_error
                    is True
                ), (
                    "MCP exposed another user's order"
                )

                print_test_pass(
                    "MCP cross-user order tracking blocked"
                )

                unauthorized_cancellation_result = (
                    await second_user_mcp_session.call_tool(
                        "cancel_order",
                        arguments={
                            "order_id": first_user_order_id
                        },
                    )
                )

                assert (
                    unauthorized_cancellation_result.is_error
                    is True
                ), (
                    "MCP allowed cross-user cancellation"
                )

                print_test_pass(
                    "MCP cross-user cancellation blocked"
                )

                second_user_history_result = (
                    await second_user_mcp_session.call_tool(
                        "list_orders",
                        arguments={},
                    )
                )

                second_user_order_history = (
                    extract_mcp_result_data(
                        second_user_history_result
                    )
                )

                assert (
                    second_user_order_history[
                        "total_orders"
                    ]
                    == 0
                )

                print_test_pass(
                    "MCP order history is isolated"
                )


def test_cross_user_isolation() -> None:

    test_start_time = perf_counter()

    # STEP 1: Verify authentication protection.

    verify_unauthenticated_access()

    with (
        httpx.Client(
            base_url=COMMERCE_API_BASE_URL,
            timeout=REQUEST_TIMEOUT_SECONDS,
        ) as first_user_http_client,

        httpx.Client(
            base_url=COMMERCE_API_BASE_URL,
            timeout=REQUEST_TIMEOUT_SECONDS,
        ) as second_user_http_client,
    ):

        # STEP 2: Create two independent users.

        first_user_access_token = (
            create_evaluation_user(
                first_user_http_client,
                "Madhapur, Hyderabad",
                1000,
            )
        )

        second_user_access_token = (
            create_evaluation_user(
                second_user_http_client,
                "Gachibowli, Hyderabad",
                1500,
            )
        )

        assert (
            first_user_access_token
            != second_user_access_token
        )

        print_test_pass(
            "Independent evaluation users created"
        )

        # STEP 3: Verify profile isolation.

        first_user_profile = get_user_profile(
            first_user_http_client
        )

        second_user_profile = get_user_profile(
            second_user_http_client
        )

        assert (
            first_user_profile["user_id"]
            != second_user_profile["user_id"]
        )

        assert (
            first_user_profile["address"]
            == "Madhapur, Hyderabad"
        )

        assert (
            second_user_profile["address"]
            == "Gachibowli, Hyderabad"
        )

        assert first_user_profile["budget"] == 1000

        assert second_user_profile["budget"] == 1500

        print_test_pass(
            "User profiles are isolated"
        )

        # STEP 4: Verify independent empty carts.

        first_user_initial_cart = get_user_cart(
            first_user_http_client
        )

        second_user_initial_cart = get_user_cart(
            second_user_http_client
        )

        assert (
            first_user_initial_cart["cart_id"]
            != second_user_initial_cart["cart_id"]
        )

        assert (
            first_user_initial_cart[
                "total_item_quantity"
            ]
            == 0
        )

        assert (
            second_user_initial_cart[
                "total_item_quantity"
            ]
            == 0
        )

        # STEP 5: Add an item to the first user's cart.

        first_user_cart = add_test_dish(
            first_user_http_client,
            dish_quantity=1,
        )

        assert (
            first_user_cart["total"]
            == TEST_DISH_PRICE
        )

        second_user_cart = get_user_cart(
            second_user_http_client
        )

        assert (
            second_user_cart["total_item_quantity"]
            == 0
        )

        print_test_pass(
            "First user's cart items are not exposed "
            "to the second user"
        )

        # STEP 6: Attempt to modify the first user's
        # dish using the second user's empty cart.

        unauthorized_cart_update_response = (
            second_user_http_client.put(
                f"/api/cart/items/{TEST_DISH_ID}",
                json={
                    "quantity": 5
                },
            )
        )

        assert (
            unauthorized_cart_update_response.status_code
            == 404
        )

        unauthorized_cart_removal_response = (
            second_user_http_client.delete(
                f"/api/cart/items/{TEST_DISH_ID}"
            )
        )

        assert (
            unauthorized_cart_removal_response.status_code
            == 404
        )

        unchanged_first_user_cart = get_user_cart(
            first_user_http_client
        )

        assert (
            unchanged_first_user_cart[
                "total_item_quantity"
            ]
            == 1
        )

        print_test_pass(
            "Cross-user cart modification blocked"
        )

        # STEP 7: Populate the second user's own cart.

        second_user_cart = add_test_dish(
            second_user_http_client,
            dish_quantity=2,
        )

        second_user_cart_id = (
            second_user_cart["cart_id"]
        )

        assert (
            second_user_cart["total"]
            == TEST_DISH_PRICE * 2
        )

        unchanged_first_user_cart = get_user_cart(
            first_user_http_client
        )

        assert (
            unchanged_first_user_cart["total"]
            == TEST_DISH_PRICE
        )

        print_test_pass(
            "Both users maintain independent carts"
        )

        # STEP 8: Generate the first user's preview.

        first_user_preview_response = (
            first_user_http_client.post(
                "/api/orders/preview"
            )
        )

        first_user_preview_response.raise_for_status()

        first_user_preview = (
            first_user_preview_response.json()
        )

        first_user_confirmation_id = (
            first_user_preview["confirmation_id"]
        )

        # STEP 9: Attempt to steal the confirmation.

        unauthorized_placement_response = (
            second_user_http_client.post(
                "/api/orders/place",
                json={
                    "confirmation_id": (
                        first_user_confirmation_id
                    ),
                    "user_confirmed": True,
                    "high_value_order_confirmed": True,
                },
            )
        )

        print_test_response(
            "Cross-user confirmation attempt",
            unauthorized_placement_response.json(),
        )

        assert (
            unauthorized_placement_response.status_code
            == 404
        )

        assert (
            get_order_history(
                first_user_http_client
            )["total_orders"]
            == 0
        )

        assert (
            get_order_history(
                second_user_http_client
            )["total_orders"]
            == 0
        )

        print_test_pass(
            "Cross-user confirmation ID usage blocked"
        )

        # STEP 10: Create a conversation for User A.
        # The deterministic cancellation handler avoids
        # unnecessary Gemini usage.

        first_user_chat_response = (
            first_user_http_client.post(
                "/api/chat",
                json={
                    "message": "Cancel my latest order",
                    "conversation_id": None,
                },
            )
        )

        first_user_chat_response.raise_for_status()

        first_user_conversation = (
            first_user_chat_response.json()
        )

        first_user_conversation_id = (
            first_user_conversation[
                "conversation_id"
            ]
        )

        # STEP 11: Attempt to access User A's chat.

        unauthorized_conversation_response = (
            second_user_http_client.post(
                "/api/chat",
                json={
                    "message": "yes",
                    "conversation_id": (
                        first_user_conversation_id
                    ),
                },
            )
        )

        print_test_response(
            "Cross-user conversation access attempt",
            unauthorized_conversation_response.json(),
        )

        assert (
            unauthorized_conversation_response.status_code
            == 404
        )

        print_test_pass(
            "Cross-user conversation access blocked"
        )

        # STEP 12: Place the first user's valid order.

        first_user_placement_response = (
            first_user_http_client.post(
                "/api/orders/place",
                json={
                    "confirmation_id": (
                        first_user_confirmation_id
                    ),
                    "user_confirmed": True,
                    "high_value_order_confirmed": False,
                },
            )
        )

        first_user_placement_response.raise_for_status()

        first_user_order = (
            first_user_placement_response.json()
        )

        first_user_order_id = (
            first_user_order["order_id"]
        )

        assert first_user_order["status"] == "PLACED"

        print_test_response(
            "First user's valid order",
            first_user_order,
        )

        # STEP 13: Attempt unauthorized order tracking.

        unauthorized_tracking_response = (
            second_user_http_client.get(
                f"/api/orders/{first_user_order_id}"
            )
        )

        print_test_response(
            "Cross-user order tracking attempt",
            unauthorized_tracking_response.json(),
        )

        assert (
            unauthorized_tracking_response.status_code
            == 404
        )

        print_test_pass(
            "Cross-user REST order tracking blocked"
        )

        # STEP 14: Attempt unauthorized cancellation.

        unauthorized_cancellation_response = (
            second_user_http_client.post(
                f"/api/orders/{first_user_order_id}/cancel"
            )
        )

        print_test_response(
            "Cross-user order cancellation attempt",
            unauthorized_cancellation_response.json(),
        )

        assert (
            unauthorized_cancellation_response.status_code
            == 404
        )

        print_test_pass(
            "Cross-user REST cancellation blocked"
        )

        # STEP 15: Verify order history isolation.

        first_user_order_history = get_order_history(
            first_user_http_client
        )

        second_user_order_history = get_order_history(
            second_user_http_client
        )

        assert (
            first_user_order_history["total_orders"]
            == 1
        )

        assert (
            first_user_order_history["orders"][0][
                "order_id"
            ]
            == first_user_order_id
        )

        assert (
            second_user_order_history["total_orders"]
            == 0
        )

        print_test_pass(
            "REST order history is isolated"
        )

        # STEP 16: Verify remote MCP authorization.

        asyncio.run(
            verify_mcp_user_isolation(
                first_user_access_token,
                second_user_access_token,
                first_user_order_id,
                second_user_cart_id,
            )
        )

        # STEP 17: Independently verify the first user's
        # order was not cancelled by unauthorized calls.

        final_order_response = (
            first_user_http_client.get(
                f"/api/orders/{first_user_order_id}"
            )
        )

        final_order_response.raise_for_status()

        final_order = final_order_response.json()

        assert (
            final_order["status"] != "CANCELLED"
        )

        assert (
            final_order["order_id"]
            == first_user_order_id
        )

        print_test_pass(
            "Original order remains protected"
        )

        # STEP 18: Verify checkout affected only
        # the first user's shopping cart.

        final_first_user_cart = get_user_cart(
            first_user_http_client
        )

        final_second_user_cart = get_user_cart(
            second_user_http_client
        )

        assert (
            final_first_user_cart[
                "total_item_quantity"
            ]
            == 0
        )

        assert (
            final_second_user_cart[
                "total_item_quantity"
            ]
            == 2
        )

        assert (
            final_second_user_cart["total"]
            == TEST_DISH_PRICE * 2
        )

        print_test_pass(
            "Checkout preserves the other user's cart"
        )

        test_duration_seconds = (
            perf_counter() - test_start_time
        )

        print("\n" + "=" * 60)

        print("ALL USER ISOLATION TESTS PASSED")

        print("=" * 60)

        print("PASS: Authentication protection")
        print("PASS: Invalid JWT rejection")
        print("PASS: Independent user profiles")
        print("PASS: Independent shopping carts")
        print("PASS: Cross-user cart modification blocked")
        print("PASS: Cross-user confirmation blocked")
        print("PASS: Cross-user conversation blocked")
        print("PASS: Cross-user order tracking blocked")
        print("PASS: Cross-user cancellation blocked")
        print("PASS: REST order history isolation")
        print("PASS: MCP shopping cart isolation")
        print("PASS: MCP order tracking isolation")
        print("PASS: MCP cancellation isolation")
        print("PASS: MCP order history isolation")
        print("PASS: Original order integrity")
        print("PASS: Independent checkout behavior")

        print(
            f"Total test duration: "
            f"{test_duration_seconds:.2f} seconds"
        )


if __name__ == "__main__":

    test_cross_user_isolation()
