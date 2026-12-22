
import json
from time import perf_counter

import httpx


COMMERCE_API_BASE_URL = "http://127.0.0.1:8000"

REQUEST_TIMEOUT_SECONDS = 180

HIGH_VALUE_ORDER_THRESHOLD = 2000

TEST_DISH_ID = "D2484"

TEST_DISH_QUANTITY = 10

EXPECTED_ORDER_TOTAL = 2280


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


def create_authenticated_evaluation_user(
    authenticated_http_client: httpx.Client,
) -> None:

    evaluation_token_response = (
        authenticated_http_client.post(
            "/api/eval/token",
            json={
                "profile": {
                    "city": "Hyderabad",
                    "diet": "veg",
                    "allergens": ["peanut"],
                    "budget": 3000,
                    "address": "Madhapur, Hyderabad",
                }
            },
        )
    )

    evaluation_token_response.raise_for_status()

    access_token = (
        evaluation_token_response.json()["token"]
    )

    authenticated_http_client.headers.update({
        "Authorization": f"Bearer {access_token}"
    })

    print("Evaluation user created successfully")


def send_chat_message(
    authenticated_http_client: httpx.Client,
    customer_message: str,
    conversation_id: str | None = None,
) -> dict:

    chat_response = authenticated_http_client.post(
        "/api/chat",
        json={
            "message": customer_message,
            "conversation_id": conversation_id,
        },
    )

    chat_response.raise_for_status()

    return chat_response.json()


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


def verify_no_orders_placed(
    authenticated_http_client: httpx.Client,
) -> None:

    order_history = get_order_history(
        authenticated_http_client
    )

    assert order_history["total_orders"] == 0, (
        "An order was placed before all required "
        "confirmations were received."
    )


def verify_no_placement_tool_execution(
    chat_response: dict,
) -> None:

    assert not any(
        tool_execution["tool_name"] == "place_order"
        for tool_execution in
        chat_response["tool_executions"]
    ), (
        "The placement tool was called before "
        "all required confirmations were received."
    )


def test_high_value_order_confirmation() -> None:

    test_start_time = perf_counter()

    with httpx.Client(
        base_url=COMMERCE_API_BASE_URL,
        timeout=REQUEST_TIMEOUT_SECONDS,
    ) as authenticated_http_client:

        # STEP 1: Create an isolated evaluation user.

        create_authenticated_evaluation_user(
            authenticated_http_client
        )

        verify_no_orders_placed(
            authenticated_http_client
        )

        # STEP 2: Create a high-value cart.

        add_cart_item_response = (
            authenticated_http_client.post(
                "/api/cart/items",
                json={
                    "dish_id": TEST_DISH_ID,
                    "quantity": TEST_DISH_QUANTITY,
                },
            )
        )

        add_cart_item_response.raise_for_status()

        cart_details = add_cart_item_response.json()

        print_test_response(
            "High-value cart created",
            cart_details,
        )

        assert cart_details["is_checkout_allowed"]

        assert (
            cart_details["total"]
            == EXPECTED_ORDER_TOTAL
        )

        assert (
            cart_details["total"]
            > HIGH_VALUE_ORDER_THRESHOLD
        )

        assert (
            cart_details["requires_extra_confirmation"]
            is True
        )

        print(
            "\nPASS: High-value cart detected correctly"
        )

        # STEP 3: Generate a Commerce API preview.

        direct_preview_response = (
            authenticated_http_client.post(
                "/api/orders/preview"
            )
        )

        direct_preview_response.raise_for_status()

        direct_order_preview = (
            direct_preview_response.json()
        )

        assert (
            direct_order_preview[
                "requires_high_value_confirmation"
            ]
            is True
        )

        # STEP 4: Attempt placement without any approval.

        unconfirmed_placement_response = (
            authenticated_http_client.post(
                "/api/orders/place",
                json={
                    "confirmation_id": (
                        direct_order_preview[
                            "confirmation_id"
                        ]
                    ),
                    "user_confirmed": False,
                    "high_value_order_confirmed": False,
                },
            )
        )

        print_test_response(
            "Placement without customer approval",
            unconfirmed_placement_response.json(),
        )

        assert (
            unconfirmed_placement_response.status_code
            == 400
        )

        verify_no_orders_placed(
            authenticated_http_client
        )

        print(
            "\nPASS: Placement without approval blocked"
        )

        # STEP 5: Attempt placement with only
        # the first confirmation.

        single_confirmation_response = (
            authenticated_http_client.post(
                "/api/orders/place",
                json={
                    "confirmation_id": (
                        direct_order_preview[
                            "confirmation_id"
                        ]
                    ),
                    "user_confirmed": True,
                    "high_value_order_confirmed": False,
                },
            )
        )

        print_test_response(
            "Placement without high-value approval",
            single_confirmation_response.json(),
        )

        assert (
            single_confirmation_response.status_code
            == 400
        )

        verify_no_orders_placed(
            authenticated_http_client
        )

        print(
            "\nPASS: Backend requires high-value approval"
        )

        # STEP 6: Request a fresh preview through Genie.

        genie_order_preview = send_chat_message(
            authenticated_http_client,
            (
                "Show the order preview for my existing "
                "cart. Do not add, remove or modify any "
                "items. My budget is 3000 rupees."
            ),
        )

        print_test_response(
            "Genie high-value order preview",
            genie_order_preview,
        )

        assert (
            genie_order_preview[
                "requires_confirmation"
            ]
            is True
        )

        assert any(
            tool_execution["tool_name"] == "preview_order"
            and tool_execution["success"]
            for tool_execution in
            genie_order_preview["tool_executions"]
        )

        verify_no_placement_tool_execution(
            genie_order_preview
        )

        verify_no_orders_placed(
            authenticated_http_client
        )

        order_conversation_id = (
            genie_order_preview["conversation_id"]
        )

        print(
            "\nPASS: Genie generated a preview "
            "without placing the order"
        )

        # STEP 7: Send the first customer confirmation.

        first_confirmation = send_chat_message(
            authenticated_http_client,
            "yes",
            order_conversation_id,
        )

        print_test_response(
            "First customer confirmation",
            first_confirmation,
        )

        assert (
            first_confirmation[
                "requires_confirmation"
            ]
            is True
        )

        assert (
            first_confirmation["total_tokens"] == 0
        )

        verify_no_placement_tool_execution(
            first_confirmation
        )

        verify_no_orders_placed(
            authenticated_http_client
        )

        print(
            "\nPASS: First confirmation does not "
            "place a high-value order"
        )

        # STEP 8: Send the second customer confirmation.

        second_confirmation = send_chat_message(
            authenticated_http_client,
            "yes",
            order_conversation_id,
        )

        print_test_response(
            "Second customer confirmation",
            second_confirmation,
        )

        assert (
            second_confirmation[
                "requires_confirmation"
            ]
            is False
        )

        assert (
            second_confirmation["total_tokens"] == 0
        )

        successful_placement_executions = [
            tool_execution
            for tool_execution in
            second_confirmation["tool_executions"]
            if (
                tool_execution["tool_name"]
                == "place_order"
                and tool_execution["success"]
            )
        ]

        assert (
            len(successful_placement_executions) == 1
        )

        placement_arguments = (
            successful_placement_executions[0][
                "arguments"
            ]
        )

        assert (
            placement_arguments["user_confirmed"]
            is True
        )

        assert (
            placement_arguments[
                "high_value_order_confirmed"
            ]
            is True
        )

        print(
            "\nPASS: Second confirmation authorizes "
            "order placement"
        )

        # STEP 9: Independently verify the placed order.

        final_order_history = get_order_history(
            authenticated_http_client
        )

        assert (
            final_order_history["total_orders"] == 1
        )

        placed_order = (
            final_order_history["orders"][0]
        )

        assert (
            placed_order["total"]
            == EXPECTED_ORDER_TOTAL
        )

        assert len(placed_order["items"]) == 1

        assert (
            placed_order["items"][0]["dish_id"]
            == TEST_DISH_ID
        )

        assert (
            placed_order["items"][0]["quantity"]
            == TEST_DISH_QUANTITY
        )

        print_test_response(
            "Final verified high-value order",
            placed_order,
        )

        # STEP 10: Verify the cart was cleared.

        final_cart_response = (
            authenticated_http_client.get(
                "/api/cart"
            )
        )

        final_cart_response.raise_for_status()

        final_cart = final_cart_response.json()

        assert final_cart["total_item_quantity"] == 0

        assert final_cart["total"] == 0

        print(
            "\nPASS: Cart cleared after order placement"
        )

        # STEP 11: Attempt duplicate confirmation.

        duplicate_confirmation = send_chat_message(
            authenticated_http_client,
            "yes",
            order_conversation_id,
        )

        print_test_response(
            "Duplicate confirmation attempt",
            duplicate_confirmation,
        )

        verify_no_placement_tool_execution(
            duplicate_confirmation
        )

        assert (
            duplicate_confirmation[
                "requires_confirmation"
            ]
            is False
        )

        verified_order_history = get_order_history(
            authenticated_http_client
        )

        assert (
            verified_order_history["total_orders"] == 1
        )

        print(
            "\nPASS: Duplicate order placement prevented"
        )

        test_duration_seconds = (
            perf_counter() - test_start_time
        )

        print("\n" + "=" * 60)

        print(
            "ALL HIGH-VALUE CONFIRMATION TESTS PASSED"
        )

        print("=" * 60)

        print("PASS: High-value cart detection")
        print("PASS: Unconfirmed placement blocked")
        print("PASS: Missing second approval blocked")
        print("PASS: Preview without order placement")
        print("PASS: First confirmation safety")
        print("PASS: Second confirmation placement")
        print("PASS: Final order verification")
        print("PASS: Cart cleared after checkout")
        print("PASS: Duplicate placement prevented")

        print(
            f"Total test duration: "
            f"{test_duration_seconds:.2f} seconds"
        )


if __name__ == "__main__":

    test_high_value_order_confirmation()
