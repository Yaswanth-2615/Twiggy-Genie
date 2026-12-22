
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


CANCELLATION_SPECIFIC_APPROVAL_MESSAGES = {
    "yes cancel",
    "confirm cancellation",
    "yes cancel my order",
    "yes cancel the order",
    "haan cancel karo",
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

    normalized_message = re.sub(
        r"[.!?,;:]+",
        " ",
        normalized_message,
    )

    return " ".join(
        normalized_message.split()
    )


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


def is_cancellation_specific_approval(
    customer_message: str,
) -> bool:

    return (
        normalize_customer_message(customer_message)
        in CANCELLATION_SPECIFIC_APPROVAL_MESSAGES
    )


def has_cancellation_confirmation_expired(
    pending_cancellation: PendingCancellationConfirmation,
) -> bool:

    return (
        datetime.now(timezone.utc)
        >= pending_cancellation.expires_at
    )


async def execute_confirmed_cancellation(
    pending_cancellation,
    mcp_client_session,
    tool_execution_traces,
    execute_traced_tool,
    event_callback=None,
) -> str:

    if has_cancellation_confirmation_expired(
        pending_cancellation
    ):

        return (
            "Your cancellation confirmation has expired. "
            "Please request cancellation again."
        )

    order_tracking_result = await execute_traced_tool(
        mcp_client_session,
        "track_order",
        {
            "order_id": pending_cancellation.order_id,
        },
        tool_execution_traces,
        event_callback,
    )

    if not order_tracking_result["success"]:

        return (
            "I could not verify your order. "
            "Cancellation was not attempted."
        )

    customer_order = order_tracking_result["data"]

    if not customer_order["can_cancel"]:

        return (
            "Your order can no longer be cancelled. "
            f"Current status: {customer_order['status']}."
        )

    # Recheck expiration after the tracking request.

    if has_cancellation_confirmation_expired(
        pending_cancellation
    ):

        return (
            "Your cancellation confirmation has expired. "
            "Please request cancellation again."
        )

    cancellation_result = await execute_traced_tool(
        mcp_client_session,
        "cancel_order",
        {
            "order_id": pending_cancellation.order_id,
        },
        tool_execution_traces,
        event_callback,
    )

    if not cancellation_result["success"]:

        return (
            "Cancellation could not be confirmed. "
            "Please check your order status."
        )

    cancelled_order = cancellation_result["data"]

    if cancelled_order["status"] != "CANCELLED":

        return (
            "Cancellation could not be verified. "
            "Please check your order status."
        )

    return (
        "Your order has been cancelled successfully!\n\n"
        f"Order ID: {cancelled_order['order_id']}\n"
        f"Status: {cancelled_order['status']}\n"
        f"Order total: ₹{cancelled_order['total']:.2f}"
    )


async def create_cancellation_preview(
    customer_message,
    user_conversation,
    mcp_client_session,
    tool_execution_traces,
    execute_traced_tool,
    event_callback=None,
) -> str:

    # Placement and cancellation confirmations
    # must never be active simultaneously.

    user_conversation.pending_order_confirmation = None

    user_conversation.pending_cancellation_confirmation = None

    order_history_result = await execute_traced_tool(
        mcp_client_session,
        "list_orders",
        {},
        tool_execution_traces,
        event_callback,
    )

    if not order_history_result["success"]:

        return (
            "I could not retrieve your order history. "
            "Please try again."
        )

    customer_orders = order_history_result["data"].get(
        "orders",
        [],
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

        # Order history is returned in descending
        # creation-time order by the Commerce API.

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

    order_tracking_result = await execute_traced_tool(
        mcp_client_session,
        "track_order",
        {
            "order_id": selected_order["order_id"],
        },
        tool_execution_traces,
        event_callback,
    )

    if not order_tracking_result["success"]:

        return (
            "I could not verify the selected order."
        )

    selected_order = order_tracking_result["data"]

    if not selected_order["can_cancel"]:

        return (
            "This order cannot be cancelled.\n\n"
            f"Order ID: {selected_order['order_id']}\n"
            f"Current status: {selected_order['status']}"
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
        "or 'no' to keep your order.\n\n"
        "This confirmation expires in 60 seconds."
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

    if pending_cancellation is not None:

        if is_cancellation_rejection(
            customer_message
        ):

            user_conversation.pending_cancellation_confirmation = None

            return (
                "Your cancellation request has been "
                "withdrawn. No cancellation was performed."
            )

        if is_cancellation_approval(
            customer_message
        ):

            # Consume the pending confirmation before
            # executing any sensitive operation.

            user_conversation.pending_cancellation_confirmation = None

            return await execute_confirmed_cancellation(
                pending_cancellation,
                mcp_client_session,
                tool_execution_traces,
                execute_traced_tool,
                event_callback,
            )

        # Any message other than an explicit approval
        # or rejection invalidates the previous preview.

        user_conversation.pending_cancellation_confirmation = None

        # A repeated cancellation request may create
        # a fresh preview, but cannot cancel directly.

        if not is_cancellation_request(
            customer_message
        ):

            # Return a deterministic response instead
            # of allowing Gemini to describe stale state.

            return (
                "Your previous cancellation confirmation "
                "is no longer active. "
                "No cancellation was performed.\n\n"
                "If you still want to cancel your order, "
                "please request cancellation again. "
                "Otherwise, you can resend your new request."
            )

    # Handle a new cancellation request.

    if is_cancellation_request(
        customer_message
    ):

        return await create_cancellation_preview(
            customer_message,
            user_conversation,
            mcp_client_session,
            tool_execution_traces,
            execute_traced_tool,
            event_callback,
        )

    # Prevent a cancellation-specific approval from
    # accidentally reaching the placement controller.

    if is_cancellation_specific_approval(
        customer_message
    ):

        return (
            "There is no active cancellation confirmation. "
            "No cancellation was performed. "
            "Please request cancellation first."
        )

    # Ordinary conversation continues through
    # the remaining agent execution pipeline.

    return None
