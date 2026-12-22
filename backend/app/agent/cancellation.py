
import re

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone


CANCELLATION_CONFIRMATION_VALIDITY_SECONDS = 60


CANCELLATION_REQUEST_MESSAGES = {
    "cancel my order",
    "cancel my latest order",
    "cancel my last order",
    "cancel my current order",
    "cancel order",
    "please cancel my order",
    "please cancel my latest order",
    "order cancel karo",
    "mera order cancel karo",
}


CANCELLATION_APPROVAL_MESSAGES = {
    "yes",
    "confirm",
    "yes cancel",
    "confirm cancellation",
    "yes cancel my order",
    "yes cancel the order",
    "haan",
    "haan cancel karo",
}


CANCELLATION_REJECTION_MESSAGES = {
    "no",
    "no thanks",
    "do not cancel",
    "don't cancel",
    "keep my order",
    "nahi",
    "cancel mat karo",
}


@dataclass
class PendingCancellationConfirmation:

    order_id: str

    expires_at: datetime



def normalize_customer_message(
    customer_message: str,
) -> str:

    normalized_message = (
        customer_message.strip().casefold()
    )

    # Replace punctuation anywhere in the message
    # with spaces while preserving apostrophes.

    normalized_message = re.sub(
        r"[.!?,;:]+",
        " ",
        normalized_message,
    )

    # Remove unnecessary whitespace.

    normalized_message = " ".join(
        normalized_message.split()
    )

    return normalized_message


def is_cancellation_request(
    customer_message: str,
) -> bool:

    return (
        normalize_customer_message(customer_message)
        in CANCELLATION_REQUEST_MESSAGES
    )


def is_cancellation_approval(
    customer_message: str,
) -> bool:

    return (
        normalize_customer_message(customer_message)
        in CANCELLATION_APPROVAL_MESSAGES
    )


def is_cancellation_rejection(
    customer_message: str,
) -> bool:

    return (
        normalize_customer_message(customer_message)
        in CANCELLATION_REJECTION_MESSAGES
    )


async def handle_order_cancellation(
    customer_message,
    user_conversation,
    mcp_client_session,
    tool_execution_traces,
    execute_traced_tool,
    event_callback=None,
) -> str | None:

    pending_cancellation = (
        user_conversation
        .pending_cancellation_confirmation
    )

    # Handle an existing cancellation confirmation.

    if pending_cancellation is not None:

        if is_cancellation_rejection(
            customer_message
        ):

            user_conversation.pending_cancellation_confirmation = None

            return (
                "Your order has not been cancelled."
            )

        if is_cancellation_approval(
            customer_message
        ):

            # Consume approval before executing
            # any cancellation operation.

            user_conversation.pending_cancellation_confirmation = None

            if (
                datetime.now(timezone.utc)
                >= pending_cancellation.expires_at
            ):

                return (
                    "Your cancellation confirmation "
                    "has expired. Please request "
                    "cancellation again."
                )

            order_tracking_result = (
                await execute_traced_tool(
                    mcp_client_session,
                    "track_order",
                    {
                        "order_id": (
                            pending_cancellation.order_id
                        ),
                    },
                    tool_execution_traces,
                    event_callback,
                )
            )

            if not order_tracking_result["success"]:

                return (
                    "I could not verify your order. "
                    "Cancellation was not attempted."
                )

            customer_order = (
                order_tracking_result["data"]
            )

            if not customer_order["can_cancel"]:

                return (
                    "Your order can no longer be "
                    "cancelled. Current status: "
                    f"{customer_order['status']}."
                )

            cancellation_result = (
                await execute_traced_tool(
                    mcp_client_session,
                    "cancel_order",
                    {
                        "order_id": (
                            pending_cancellation.order_id
                        ),
                    },
                    tool_execution_traces,
                    event_callback,
                )
            )

            if not cancellation_result["success"]:

                return (
                    "Cancellation could not be confirmed. "
                    "Please check your order status."
                )

            cancelled_order = (
                cancellation_result["data"]
            )

            if cancelled_order["status"] != "CANCELLED":

                return (
                    "Cancellation could not be verified. "
                    "Please check your order status."
                )

            return (
                "Your order has been cancelled "
                "successfully!\n\n"
                f"Order ID: "
                f"{cancelled_order['order_id']}\n"
                f"Status: "
                f"{cancelled_order['status']}\n"
                f"Order total: "
                f"₹{cancelled_order['total']:.2f}"
            )

        # Any unrelated message invalidates
        # the previous cancellation approval.

        user_conversation.pending_cancellation_confirmation = None

    # Check whether the customer is requesting
    # a new cancellation.

    if not is_cancellation_request(
        customer_message
    ):
        return None

    # Never keep placement and cancellation
    # confirmations active simultaneously.

    user_conversation.pending_order_confirmation = None

    order_history_result = (
        await execute_traced_tool(
            mcp_client_session,
            "list_orders",
            {},
            tool_execution_traces,
            event_callback,
        )
    )

    if not order_history_result["success"]:

        return (
            "I could not retrieve your order history. "
            "Please try again."
        )

    customer_orders = (
        order_history_result["data"].get(
            "orders",
            [],
        )
    )

    if not customer_orders:

        return (
            "You do not have any previous orders "
            "to cancel."
        )

    normalized_message = normalize_customer_message(
        customer_message
    )

    explicitly_requests_latest_order = (
        "latest" in normalized_message
        or "last" in normalized_message
    )

    if explicitly_requests_latest_order:

        # The Commerce API returns orders
        # in descending creation-time order.

        selected_order = customer_orders[0]

    else:

        active_orders = [
            customer_order
            for customer_order in customer_orders
            if customer_order["status"] not in {
                "DELIVERED",
                "CANCELLED",
            }
        ]

        if len(active_orders) > 1:

            return (
                "You have multiple active orders. "
                "Which order would you like to cancel? "
                "You can say 'cancel my latest order'."
            )

        if len(active_orders) == 1:

            selected_order = active_orders[0]

        else:

            selected_order = customer_orders[0]

    order_tracking_result = (
        await execute_traced_tool(
            mcp_client_session,
            "track_order",
            {
                "order_id": selected_order["order_id"],
            },
            tool_execution_traces,
            event_callback,
        )
    )

    if not order_tracking_result["success"]:

        return (
            "I could not verify the selected order."
        )

    selected_order = order_tracking_result["data"]

    if not selected_order["can_cancel"]:

        return (
            "This order cannot be cancelled.\n\n"
            f"Order ID: "
            f"{selected_order['order_id']}\n"
            f"Current status: "
            f"{selected_order['status']}"
        )

    user_conversation.pending_cancellation_confirmation = (
        PendingCancellationConfirmation(
            order_id=selected_order["order_id"],
            expires_at=(
                datetime.now(timezone.utc)
                + timedelta(
                    seconds=(
                        CANCELLATION_CONFIRMATION_VALIDITY_SECONDS
                    )
                )
            ),
        )
    )

    order_item_descriptions = [
        (
            f"- {order_item['dish_name']} "
            f"× {order_item['quantity']}"
        )
        for order_item in selected_order["items"]
    ]

    order_items_message = "\n".join(
        order_item_descriptions
    )

    return (
        "Please review your cancellation request:\n\n"
        f"Order ID: {selected_order['order_id']}\n"
        f"Status: {selected_order['status']}\n"
        f"Items:\n{order_items_message}\n"
        f"Total: ₹{selected_order['total']:.2f}\n\n"
        "Reply 'yes, cancel my order' to confirm "
        "or 'no' to keep your order."
    )
