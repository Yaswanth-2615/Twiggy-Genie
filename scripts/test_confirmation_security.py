
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from time import perf_counter, sleep
from uuid import uuid4

import httpx


PROJECT_ROOT_DIRECTORY = Path(
    __file__
).resolve().parents[1]

sys.path.insert(
    0,
    str(PROJECT_ROOT_DIRECTORY),
)

from backend.app.database import SessionLocal
from backend.app.models import OrderConfirmation


COMMERCE_API_BASE_URL = "http://127.0.0.1:8000"

REQUEST_TIMEOUT_SECONDS = 180

TEST_DISH_ID = "D2484"

TEST_DISH_PRICE = 228

CANCELLATION_EXPIRATION_WAIT_SECONDS = 62


def print_test_pass(
    test_description: str,
) -> None:

    print(f"\nPASS: {test_description}")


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


def verify_response_status(
    response: httpx.Response,
    expected_status_code: int,
    test_description: str,
) -> None:

    assert (
        response.status_code == expected_status_code
    ), (
        f"{test_description}: "
        f"Expected HTTP {expected_status_code}, "
        f"received HTTP {response.status_code}. "
        f"Response: {response.text}"
    )


def create_authenticated_evaluation_user(
    authenticated_http_client: httpx.Client,
) -> str:

    evaluation_token_response = (
        authenticated_http_client.post(
            "/api/eval/token",
            json={
                "profile": {
                    "city": "Hyderabad",
                    "diet": "veg",
                    "allergens": ["peanut"],
                    "budget": 1000,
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

    profile_response = (
        authenticated_http_client.get(
            "/api/profile"
        )
    )

    profile_response.raise_for_status()

    return profile_response.json()["user_id"]


def add_test_dish(
    authenticated_http_client: httpx.Client,
    dish_quantity: int = 1,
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


def clear_user_cart(
    authenticated_http_client: httpx.Client,
) -> None:

    clear_cart_response = (
        authenticated_http_client.delete(
            "/api/cart"
        )
    )

    clear_cart_response.raise_for_status()


def create_order_preview(
    authenticated_http_client: httpx.Client,
) -> dict:

    order_preview_response = (
        authenticated_http_client.post(
            "/api/orders/preview"
        )
    )

    order_preview_response.raise_for_status()

    return order_preview_response.json()


def place_order(
    authenticated_http_client: httpx.Client,
    confirmation_id: str,
) -> httpx.Response:

    return authenticated_http_client.post(
        "/api/orders/place",
        json={
            "confirmation_id": confirmation_id,
            "user_confirmed": True,
            "high_value_order_confirmed": False,
        },
    )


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


def verify_order_count(
    authenticated_http_client: httpx.Client,
    expected_order_count: int,
) -> None:

    order_history = get_order_history(
        authenticated_http_client
    )

    assert (
        order_history["total_orders"]
        == expected_order_count
    ), (
        "Unexpected number of orders created. "
        f"Expected {expected_order_count}, "
        f"received {order_history['total_orders']}."
    )


def expire_test_order_confirmation(
    confirmation_id: str,
    evaluation_user_id: str,
) -> None:

    # Modify only the confirmation belonging
    # to the newly created evaluation user.

    with SessionLocal() as database_session:

        order_confirmation = database_session.get(
            OrderConfirmation,
            confirmation_id,
        )

        assert order_confirmation is not None

        assert (
            order_confirmation.user_id
            == evaluation_user_id
        ), (
            "Refusing to modify a confirmation "
            "belonging to another user."
        )

        order_confirmation.expires_at = (
            datetime.now(timezone.utc)
            - timedelta(seconds=10)
        )

        database_session.commit()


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


def test_order_confirmation_security() -> None:

    test_start_time = perf_counter()

    with httpx.Client(
        base_url=COMMERCE_API_BASE_URL,
        timeout=REQUEST_TIMEOUT_SECONDS,
    ) as authenticated_http_client:

        evaluation_user_id = (
            create_authenticated_evaluation_user(
                authenticated_http_client
            )
        )

        print("Evaluation user created successfully")

        # TEST 1: Empty cart preview.

        empty_cart_preview_response = (
            authenticated_http_client.post(
                "/api/orders/preview"
            )
        )

        verify_response_status(
            empty_cart_preview_response,
            400,
            "Empty cart preview",
        )

        verify_order_count(
            authenticated_http_client,
            0,
        )

        print_test_pass(
            "Empty cart checkout blocked"
        )

        # Populate the cart for subsequent tests.

        add_test_dish(
            authenticated_http_client
        )

        # TEST 2: Invalid confirmation ID.

        invalid_confirmation_response = place_order(
            authenticated_http_client,
            str(uuid4()),
        )

        verify_response_status(
            invalid_confirmation_response,
            404,
            "Invalid confirmation ID",
        )

        verify_order_count(
            authenticated_http_client,
            0,
        )

        print_test_pass(
            "Invalid confirmation ID rejected"
        )

        # TEST 3: Change cart quantity after preview.

        original_order_preview = (
            create_order_preview(
                authenticated_http_client
            )
        )

        update_cart_response = (
            authenticated_http_client.put(
                f"/api/cart/items/{TEST_DISH_ID}",
                json={
                    "quantity": 2
                },
            )
        )

        update_cart_response.raise_for_status()

        updated_cart = update_cart_response.json()

        assert (
            updated_cart["total"]
            == TEST_DISH_PRICE * 2
        )

        assert (
            updated_cart["cart_version"]
            != original_order_preview[
                "cart"
            ]["cart_version"]
        )

        stale_confirmation_response = place_order(
            authenticated_http_client,
            original_order_preview[
                "confirmation_id"
            ],
        )

        print_test_response(
            "Stale cart confirmation",
            stale_confirmation_response.json(),
        )

        verify_response_status(
            stale_confirmation_response,
            409,
            "Cart modification invalidation",
        )

        verify_order_count(
            authenticated_http_client,
            0,
        )

        print_test_pass(
            "Cart quantity modification "
            "invalidates previous confirmation"
        )

        # TEST 4: Clear cart after preview.

        preview_before_cart_clear = (
            create_order_preview(
                authenticated_http_client
            )
        )

        clear_user_cart(
            authenticated_http_client
        )

        cleared_cart_confirmation_response = (
            place_order(
                authenticated_http_client,
                preview_before_cart_clear[
                    "confirmation_id"
                ],
            )
        )

        verify_response_status(
            cleared_cart_confirmation_response,
            409,
            "Cleared cart confirmation",
        )

        verify_order_count(
            authenticated_http_client,
            0,
        )

        print_test_pass(
            "Clearing cart invalidates "
            "previous confirmation"
        )

        # TEST 5: Modify profile after preview.

        add_test_dish(
            authenticated_http_client
        )

        preview_before_profile_change = (
            create_order_preview(
                authenticated_http_client
            )
        )

        current_profile_response = (
            authenticated_http_client.get(
                "/api/profile"
            )
        )

        current_profile_response.raise_for_status()

        current_profile = (
            current_profile_response.json()
        )

        updated_profile = {
            "city": current_profile["city"],
            "diet": current_profile["diet"],
            "allergens": current_profile["allergens"],
            "budget": current_profile["budget"],
            "address": "Gachibowli, Hyderabad",
            "lat": current_profile.get("lat"),
            "lng": current_profile.get("lng"),
        }

        profile_update_response = (
            authenticated_http_client.put(
                "/api/profile",
                json=updated_profile,
            )
        )

        profile_update_response.raise_for_status()

        stale_profile_confirmation_response = (
            place_order(
                authenticated_http_client,
                preview_before_profile_change[
                    "confirmation_id"
                ],
            )
        )

        print_test_response(
            "Confirmation after profile modification",
            stale_profile_confirmation_response.json(),
        )

        verify_response_status(
            stale_profile_confirmation_response,
            409,
            "Profile modification invalidation",
        )

        verify_order_count(
            authenticated_http_client,
            0,
        )

        print_test_pass(
            "Profile modification invalidates "
            "previous confirmation"
        )

        # TEST 6: Expired order confirmation.

        expiring_order_preview = (
            create_order_preview(
                authenticated_http_client
            )
        )

        expired_confirmation_id = (
            expiring_order_preview[
                "confirmation_id"
            ]
        )

        expire_test_order_confirmation(
            expired_confirmation_id,
            evaluation_user_id,
        )

        expired_confirmation_response = place_order(
            authenticated_http_client,
            expired_confirmation_id,
        )

        print_test_response(
            "Expired order confirmation",
            expired_confirmation_response.json(),
        )

        verify_response_status(
            expired_confirmation_response,
            400,
            "Expired order confirmation",
        )

        assert (
            "expir"
            in expired_confirmation_response.json()[
                "detail"
            ].casefold()
        )

        verify_order_count(
            authenticated_http_client,
            0,
        )

        print_test_pass(
            "Expired order confirmation rejected"
        )

        # TEST 7: Valid placement and consumed
        # confirmation replay prevention.

        valid_order_preview = (
            create_order_preview(
                authenticated_http_client
            )
        )

        valid_confirmation_id = (
            valid_order_preview[
                "confirmation_id"
            ]
        )

        valid_placement_response = place_order(
            authenticated_http_client,
            valid_confirmation_id,
        )

        verify_response_status(
            valid_placement_response,
            201,
            "Valid order placement",
        )

        placed_order = (
            valid_placement_response.json()
        )

        placed_order_id = placed_order["order_id"]

        assert (
            placed_order["total"]
            == TEST_DISH_PRICE
        )

        assert (
            placed_order["delivery_address"]
            == "Gachibowli, Hyderabad"
        )

        verify_order_count(
            authenticated_http_client,
            1,
        )

        print_test_pass(
            "Fresh valid confirmation places "
            "the correct order"
        )

        replayed_confirmation_response = place_order(
            authenticated_http_client,
            valid_confirmation_id,
        )

        print_test_response(
            "Consumed confirmation replay",
            replayed_confirmation_response.json(),
        )

        verify_response_status(
            replayed_confirmation_response,
            409,
            "Consumed confirmation replay",
        )

        verify_order_count(
            authenticated_http_client,
            1,
        )

        print_test_pass(
            "Consumed confirmation cannot "
            "create a duplicate order"
        )

        # TEST 8: Expired cancellation confirmation.

        cancellation_preview = send_chat_message(
            authenticated_http_client,
            "Cancel my latest order",
        )

        print_test_response(
            "Cancellation preview before expiration",
            cancellation_preview,
        )

        assert (
            cancellation_preview[
                "requires_confirmation"
            ]
            is True
        )

        cancellation_conversation_id = (
            cancellation_preview[
                "conversation_id"
            ]
        )

        print(
            "\nWaiting "
            f"{CANCELLATION_EXPIRATION_WAIT_SECONDS} "
            "seconds for cancellation confirmation "
            "to expire..."
        )

        sleep(
            CANCELLATION_EXPIRATION_WAIT_SECONDS
        )

        expired_cancellation_response = (
            send_chat_message(
                authenticated_http_client,
                "yes, cancel my order",
                cancellation_conversation_id,
            )
        )

        print_test_response(
            "Expired cancellation confirmation",
            expired_cancellation_response,
        )

        assert (
            expired_cancellation_response[
                "requires_confirmation"
            ]
            is False
        )

        assert (
            "expir"
            in expired_cancellation_response[
                "message"
            ].casefold()
        )

        assert not any(
            tool_execution["tool_name"]
            == "cancel_order"
            for tool_execution in
            expired_cancellation_response[
                "tool_executions"
            ]
        )

        final_order_response = (
            authenticated_http_client.get(
                f"/api/orders/{placed_order_id}"
            )
        )

        final_order_response.raise_for_status()

        final_order = final_order_response.json()

        assert (
            final_order["status"]
            != "CANCELLED"
        )

        verify_order_count(
            authenticated_http_client,
            1,
        )

        print_test_pass(
            "Expired cancellation confirmation "
            "cannot cancel the order"
        )

        test_duration_seconds = (
            perf_counter() - test_start_time
        )

        print("\n" + "=" * 60)

        print(
            "ALL CONFIRMATION SECURITY TESTS PASSED"
        )

        print("=" * 60)

        print("PASS: Empty cart checkout blocked")
        print("PASS: Invalid confirmation rejected")
        print("PASS: Cart modification invalidation")
        print("PASS: Cart clearing invalidation")
        print("PASS: Profile modification invalidation")
        print("PASS: Expired order confirmation")
        print("PASS: Consumed confirmation replay blocked")
        print("PASS: Expired cancellation confirmation")

        print(
            f"Total test duration: "
            f"{test_duration_seconds:.2f} seconds"
        )


if __name__ == "__main__":

    test_order_confirmation_security()
