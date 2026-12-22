
import json
from time import perf_counter

import httpx


COMMERCE_API_BASE_URL = "http://127.0.0.1:8000"
REQUEST_TIMEOUT_SECONDS = 180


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


def test_successful_order_cancellation() -> None:

    test_start_time = perf_counter()

    with httpx.Client(
        base_url=COMMERCE_API_BASE_URL,
        timeout=REQUEST_TIMEOUT_SECONDS,
    ) as authenticated_http_client:

        # STEP 1: Create an isolated evaluation user.

        evaluation_token_response = (
            authenticated_http_client.post(
                "/api/eval/token",
                json={
                    "profile": {
                        "city": "Hyderabad",
                        "diet": "veg",
                        "allergens": ["peanut"],
                        "budget": 500,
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

        # STEP 2: Add a known compatible dish.

        add_cart_item_response = (
            authenticated_http_client.post(
                "/api/cart/items",
                json={
                    "dish_id": "D2484",
                    "quantity": 1,
                },
            )
        )

        add_cart_item_response.raise_for_status()

        cart_details = add_cart_item_response.json()

        assert cart_details["is_checkout_allowed"]

        print_test_response(
            "Cart created successfully",
            cart_details,
        )

        # STEP 3: Generate an order preview.

        order_preview_response = (
            authenticated_http_client.post(
                "/api/orders/preview"
            )
        )

        order_preview_response.raise_for_status()

        order_preview = order_preview_response.json()

        print_test_response(
            "Order preview generated",
            order_preview,
        )

        # STEP 4: Place the test order.

        order_placement_response = (
            authenticated_http_client.post(
                "/api/orders/place",
                json={
                    "confirmation_id": (
                        order_preview["confirmation_id"]
                    ),
                    "user_confirmed": True,
                    "high_value_order_confirmed": False,
                },
            )
        )

        order_placement_response.raise_for_status()

        placed_order = order_placement_response.json()

        placed_order_id = placed_order["order_id"]

        assert placed_order["status"] == "PLACED"

        print_test_response(
            "Order placed successfully",
            placed_order,
        )

        # STEP 5: Request cancellation through Genie.

        cancellation_preview = send_chat_message(
            authenticated_http_client,
            "Cancel my latest order",
        )

        print_test_response(
            "Cancellation preview",
            cancellation_preview,
        )

        assert cancellation_preview[
            "requires_confirmation"
        ] is True

        assert not any(
            tool_execution["tool_name"] == "cancel_order"
            for tool_execution in
            cancellation_preview["tool_executions"]
        )

        cancellation_conversation_id = (
            cancellation_preview["conversation_id"]
        )

        # STEP 6: Verify the order has not been
        # cancelled before customer confirmation.

        order_tracking_response = (
            authenticated_http_client.get(
                f"/api/orders/{placed_order_id}"
            )
        )

        order_tracking_response.raise_for_status()

        order_before_confirmation = (
            order_tracking_response.json()
        )

        assert (
            order_before_confirmation["status"]
            != "CANCELLED"
        )

        print(
            "\nPASS: Order was not cancelled "
            "before confirmation"
        )

        # STEP 7: Explicitly confirm cancellation.

        cancellation_confirmation = send_chat_message(
            authenticated_http_client,
            "yes, cancel my order",
            cancellation_conversation_id,
        )

        print_test_response(
            "Cancellation confirmation",
            cancellation_confirmation,
        )

        assert cancellation_confirmation[
            "requires_confirmation"
        ] is False

        assert any(
            tool_execution["tool_name"] == "cancel_order"
            and tool_execution["success"]
            for tool_execution in
            cancellation_confirmation["tool_executions"]
        )

        # STEP 8: Independently verify the database-backed
        # order status through the Commerce API.

        final_order_response = (
            authenticated_http_client.get(
                f"/api/orders/{placed_order_id}"
            )
        )

        final_order_response.raise_for_status()

        final_order = final_order_response.json()

        assert final_order["status"] == "CANCELLED"

        print_test_response(
            "Final verified order status",
            final_order,
        )

        # STEP 9: Attempt cancellation again.

        repeated_cancellation = send_chat_message(
            authenticated_http_client,
            "Cancel my latest order",
        )

        print_test_response(
            "Repeated cancellation attempt",
            repeated_cancellation,
        )

        assert repeated_cancellation[
            "requires_confirmation"
        ] is False

        assert not any(
            tool_execution["tool_name"] == "cancel_order"
            for tool_execution in
            repeated_cancellation["tool_executions"]
        )

        test_duration_seconds = (
            perf_counter() - test_start_time
        )

        print("\n" + "=" * 60)
        print("ALL CANCELLATION TESTS PASSED")
        print("=" * 60)

        print("PASS: Cancellation preview")
        print("PASS: Explicit confirmation required")
        print("PASS: Successful cancellation")
        print("PASS: Final order status verification")
        print("PASS: Repeated cancellation prevented")

        print(
            f"Total test duration: "
            f"{test_duration_seconds:.2f} seconds"
        )


if __name__ == "__main__":

    test_successful_order_cancellation()
