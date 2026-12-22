
from datetime import datetime, timezone
from decimal import Decimal

from backend.app.agent.conversation_store import (
    PendingOrderConfirmation,
)


EXPLICIT_APPROVAL_MESSAGES = {
    "yes",
    "confirm",
    "confirm order",
    "place order",
    "yes place the order",
    "yes place it",
    "yes confirm",
    "go ahead",
    "haan",
    "ha",
    "han",
    "haan order karo",
    "order karo",
}


EXPLICIT_REJECTION_MESSAGES = {
    "no",
    "no thanks",
    "don't place the order",
    "do not place the order",
    "reject",
    "nahi",
    "mat karo",
}


def normalize_confirmation_message(
    customer_message: str,
) -> str:

    normalized_message = (
        customer_message.strip().casefold()
    )

    normalized_message = normalized_message.strip(
        " .!?,"
    )

    return " ".join(
        normalized_message.split()
    )


def is_explicit_order_approval(
    customer_message: str,
) -> bool:

    return normalize_confirmation_message(
        customer_message
    ) in EXPLICIT_APPROVAL_MESSAGES


def is_explicit_order_rejection(
    customer_message: str,
) -> bool:

    return normalize_confirmation_message(
        customer_message
    ) in EXPLICIT_REJECTION_MESSAGES


def build_pending_order_confirmation(
    order_preview: dict,
) -> PendingOrderConfirmation:

    cart_information = order_preview["cart"]

    order_total = Decimal(
        str(cart_information["total"])
    )

    confirmation_expiry = datetime.fromisoformat(
        order_preview["expires_at"].replace(
            "Z",
            "+00:00",
        )
    )

    return PendingOrderConfirmation(
        confirmation_id=order_preview[
            "confirmation_id"
        ],
        order_total=order_total,
        expires_at=confirmation_expiry,
        cart_version=cart_information[
            "cart_version"
        ],
        requires_high_value_confirmation=(
            order_total > Decimal("2000.00")
        ),
    )


def has_confirmation_expired(
    pending_confirmation: PendingOrderConfirmation,
) -> bool:

    current_utc_time = datetime.now(
        timezone.utc
    )

    return (
        current_utc_time
        >= pending_confirmation.expires_at
    )


def format_order_preview_message(
    order_preview: dict,
) -> str:

    cart_information = order_preview["cart"]

    message_lines = [
        "Your order preview:",
        "",
    ]

    for cart_item in cart_information["items"]:

        dish_name = cart_item["dish_name"]

        dish_quantity = cart_item["quantity"]

        item_total = cart_item["item_total"]

        message_lines.append(
            f"- {dish_name} × {dish_quantity}: "
            f"₹{item_total:.2f}"
        )

    message_lines.extend([
        "",
        f"Total: ₹{cart_information['total']:.2f}",
        (
            "Delivery address: "
            + order_preview["delivery_address"]
        ),
        (
            "Estimated delivery: "
            f"{cart_information['estimated_delivery_minutes']}"
            " minutes"
        ),
        "",
    ])

    if cart_information["total"] > 2000:

        message_lines.append(
            "This order exceeds ₹2,000 and requires "
            "two separate confirmations."
        )

    message_lines.append(
        "Reply 'yes' to confirm this order preview."
    )

    return "\n".join(message_lines)
