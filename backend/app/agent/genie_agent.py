
import json
import re

from decimal import Decimal
from time import perf_counter

from google.genai import types

from backend.app.agent.configuration import (
    AGENT_MAXIMUM_TOOL_CALLS,
)

from backend.app.agent.conversation_store import (
    UserConversation,
    add_text_to_conversation,
)

from backend.app.agent.confirmation import (
    build_pending_order_confirmation,
    format_order_preview_message,
    has_confirmation_expired,
    is_explicit_order_approval,
    is_explicit_order_rejection,
)

from backend.app.agent.gemini_client import (
    MODEL_ALLOWED_TOOL_NAMES,
    create_gemini_client,
    build_gemini_tool_declarations,
    generate_gemini_response,
)

from backend.app.agent.mcp_client import (
    create_authenticated_mcp_session,
    discover_mcp_tools,
    execute_mcp_tool,
)


def extract_requested_budget(
    customer_message: str,
) -> Decimal | None:

    budget_pattern = (
        r"(?:under|below|within|budget(?:\s+of)?|"
        r"maximum|at most|up to)\s*"
        r"(?:₹|rs\.?|inr)?\s*"
        r"([\d,]+(?:\.\d{1,2})?)"
    )

    budget_match = re.search(
        budget_pattern,
        customer_message,
        flags=re.IGNORECASE,
    )

    if budget_match is None:
        return None

    return Decimal(
        budget_match.group(1).replace(",", "")
    )


async def execute_traced_tool(
    mcp_client_session,
    tool_name: str,
    tool_arguments: dict,
    tool_execution_traces: list,
    event_callback=None,
) -> dict:

    tool_start_time = perf_counter()

    if event_callback:
        await event_callback(
            "tool_started",
            {
                "tool_name": tool_name,
                "arguments": tool_arguments,
            },
        )

    tool_result = await execute_mcp_tool(
        mcp_client_session,
        tool_name,
        tool_arguments,
    )

    tool_execution_trace = {
        "tool_name": tool_name,
        "arguments": tool_arguments,
        "success": tool_result["success"],
        "execution_time_milliseconds": round(
            (perf_counter() - tool_start_time) * 1000,
            2,
        ),
    }

    tool_execution_traces.append(
        tool_execution_trace
    )

    if event_callback:
        await event_callback(
            "tool_completed",
            {
                **tool_execution_trace,
                "result": tool_result,
            },
        )

    return tool_result


async def handle_pending_order_confirmation(
    customer_message: str,
    user_conversation: UserConversation,
    mcp_client_session,
    tool_execution_traces: list,
    event_callback=None,
) -> str | None:

    pending_confirmation = (
        user_conversation.pending_order_confirmation
    )

    if pending_confirmation is None:

        if is_explicit_order_approval(
            customer_message
        ):
            return (
                "There is no pending order preview. "
                "Please request an order preview first."
            )

        return None

    if is_explicit_order_rejection(
        customer_message
    ):

        user_conversation.pending_order_confirmation = None

        return (
            "I have not placed your order. "
            "Your cart is still available."
        )

    if not is_explicit_order_approval(
        customer_message
    ):

        # Any new request invalidates the pending approval.
        # The customer must review a fresh preview.

        user_conversation.pending_order_confirmation = None

        return None

    if has_confirmation_expired(
        pending_confirmation
    ):

        user_conversation.pending_order_confirmation = None

        return (
            "Your order preview has expired. "
            "Please request a new preview."
        )

    if (
        pending_confirmation.requires_high_value_confirmation
        and not pending_confirmation.first_confirmation_received
    ):

        pending_confirmation.first_confirmation_received = True

        return (
            f"Your order total is "
            f"₹{pending_confirmation.order_total:.2f}. "
            "Because this exceeds ₹2,000, "
            "please reply 'yes' again to authorize placement."
        )

    current_cart_result = await execute_traced_tool(
        mcp_client_session,
        "view_cart",
        {},
        tool_execution_traces,
        event_callback,
    )

    if not current_cart_result["success"]:

        user_conversation.pending_order_confirmation = None

        return (
            "I could not verify your current cart. "
            "Please request a fresh order preview."
        )

    current_cart = current_cart_result["data"]

    current_cart_total = Decimal(
        str(current_cart["total"])
    )

    if (
        current_cart["cart_version"]
        != pending_confirmation.cart_version
        or current_cart_total
        != pending_confirmation.order_total
        or not current_cart["is_checkout_allowed"]
    ):

        user_conversation.pending_order_confirmation = None

        return (
            "Your cart has changed or is no longer valid. "
            "Please review a new order preview."
        )

    # Consume local approval before attempting placement.
    # The Commerce API also consumes the confirmation ID.

    user_conversation.pending_order_confirmation = None

    placed_order_result = await execute_traced_tool(
        mcp_client_session,
        "place_order",
        {
            "confirmation_id": (
                pending_confirmation.confirmation_id
            ),
            "user_confirmed": True,
            "high_value_order_confirmed": (
                pending_confirmation
                .first_confirmation_received
            ),
        },
        tool_execution_traces,
        event_callback,
    )

    if not placed_order_result["success"]:

        return (
            "The order could not be confirmed. "
            "Check your order history before trying again. "
            + placed_order_result.get("error", "")
        )

    placed_order = placed_order_result["data"]

    return (
        "Your order has been placed successfully!\n\n"
        f"Order ID: {placed_order['order_id']}\n"
        f"Total: ₹{placed_order['total']:.2f}\n"
        f"Status: {placed_order['status']}\n"
        "Estimated delivery: "
        f"{placed_order['estimated_delivery_minutes']} "
        "minutes."
    )


def build_chat_response(
    user_conversation,
    response_message,
    tool_execution_traces,
    input_token_count,
    output_token_count,
    total_token_count,
    request_start_time,
):

    add_text_to_conversation(
        user_conversation,
        "model",
        response_message,
    )

    return {
        "conversation_id": (
            user_conversation.conversation_id
        ),
        "message": response_message,
        "tool_executions": tool_execution_traces,
        "requires_confirmation": (
            user_conversation.pending_order_confirmation
            is not None
        ),
        "input_tokens": input_token_count,
        "output_tokens": output_token_count,
        "total_tokens": total_token_count,
        "response_time_milliseconds": round(
            (perf_counter() - request_start_time) * 1000,
            2,
        ),
    }


async def run_genie_agent(
    customer_message: str,
    access_token: str,
    user_conversation: UserConversation,
    user_profile: dict,
    event_callback=None,
) -> dict:

    request_start_time = perf_counter()

    tool_execution_traces = []

    input_token_count = 0
    output_token_count = 0
    total_token_count = 0

    async with user_conversation.conversation_lock:

        add_text_to_conversation(
            user_conversation,
            "user",
            customer_message,
        )

        async with create_authenticated_mcp_session(
            access_token
        ) as mcp_client_session:

            confirmation_response = (
                await handle_pending_order_confirmation(
                    customer_message,
                    user_conversation,
                    mcp_client_session,
                    tool_execution_traces,
                    event_callback,
                )
            )

            if confirmation_response is not None:

                return build_chat_response(
                    user_conversation,
                    confirmation_response,
                    tool_execution_traces,
                    input_token_count,
                    output_token_count,
                    total_token_count,
                    request_start_time,
                )

            available_mcp_tools = (
                await discover_mcp_tools(
                    mcp_client_session
                )
            )

            available_tool_names = {
                available_tool.name
                for available_tool in available_mcp_tools
            }

            gemini_tool_declarations = (
                build_gemini_tool_declarations(
                    available_mcp_tools
                )
            )

            requested_budget = extract_requested_budget(
                customer_message
            )

            # Only selected profile fields are sent to Gemini.

            user_profile_context = json.dumps({
                "city": user_profile["city"],
                "diet": user_profile["diet"],
                "allergens": user_profile["allergens"],
                "default_budget": user_profile["budget"],
                "requested_budget": (
                    float(requested_budget)
                    if requested_budget is not None
                    else None
                ),
            })

            conversation_contents = list(
                user_conversation.conversation_history
            )

            executed_tool_count = 0

            gemini_client = create_gemini_client()

            try:

                for reasoning_round in range(
                    AGENT_MAXIMUM_TOOL_CALLS + 1
                ):

                    gemini_response = (
                        await generate_gemini_response(
                            gemini_client,
                            conversation_contents,
                            gemini_tool_declarations,
                            user_profile_context,
                        )
                    )

                    usage_metadata = (
                        gemini_response.usage_metadata
                    )

                    if usage_metadata:

                        input_token_count += (
                            usage_metadata.prompt_token_count
                            or 0
                        )

                        output_token_count += (
                            usage_metadata.candidates_token_count
                            or 0
                        )

                        total_token_count += (
                            usage_metadata.total_token_count
                            or 0
                        )

                    if not gemini_response.candidates:

                        response_message = (
                            "I could not generate a response. "
                            "Please try again."
                        )

                        break

                    model_content = (
                        gemini_response.candidates[0].content
                    )

                    if model_content is None:

                        response_message = (
                            "I could not process that request."
                        )

                        break

                    conversation_contents.append(
                        model_content
                    )

                    requested_function_calls = [
                        response_part.function_call
                        for response_part in (
                            model_content.parts or []
                        )
                        if response_part.function_call
                        is not None
                    ]

                    if not requested_function_calls:

                        response_message = (
                            gemini_response.text
                            or "How can I help you?"
                        )

                        break

                    function_response_parts = []

                    for requested_function_call in (
                        requested_function_calls
                    ):

                        if (
                            executed_tool_count
                            >= AGENT_MAXIMUM_TOOL_CALLS
                        ):
                            return build_chat_response(
                                user_conversation,
                                "I reached the tool execution "
                                "limit. Please review your cart.",
                                tool_execution_traces,
                                input_token_count,
                                output_token_count,
                                total_token_count,
                                request_start_time,
                            )

                        tool_name = (
                            requested_function_call.name
                        )

                        tool_arguments = dict(
                            requested_function_call.args
                            or {}
                        )

                        executed_tool_count += 1

                        if (
                            tool_name
                            not in MODEL_ALLOWED_TOOL_NAMES
                            or tool_name
                            not in available_tool_names
                        ):

                            tool_result = {
                                "success": False,
                                "error": (
                                    "Tool execution is not "
                                    "authorized."
                                ),
                            }

                        else:

                            tool_result = (
                                await execute_traced_tool(
                                    mcp_client_session,
                                    tool_name,
                                    tool_arguments,
                                    tool_execution_traces,
                                    event_callback,
                                )
                            )

                        if (
                            tool_name == "preview_order"
                            and tool_result["success"]
                        ):

                            order_preview = (
                                tool_result["data"]
                            )

                            preview_total = Decimal(
                                str(
                                    order_preview[
                                        "cart"
                                    ]["total"]
                                )
                            )

                            if (
                                requested_budget is not None
                                and preview_total
                                > requested_budget
                            ):

                                user_conversation.pending_order_confirmation = None

                                return build_chat_response(
                                    user_conversation,
                                    (
                                        f"Your cart costs "
                                        f"₹{preview_total:.2f}, "
                                        "which exceeds your "
                                        "requested budget of "
                                        f"₹{requested_budget:.2f}. "
                                        "Would you like to "
                                        "modify the cart?"
                                    ),
                                    tool_execution_traces,
                                    input_token_count,
                                    output_token_count,
                                    total_token_count,
                                    request_start_time,
                                )

                            user_conversation.pending_order_confirmation = (
                                build_pending_order_confirmation(
                                    order_preview
                                )
                            )

                            # Stop immediately after preview.
                            # Never place an order in this turn.

                            return build_chat_response(
                                user_conversation,
                                format_order_preview_message(
                                    order_preview
                                ),
                                tool_execution_traces,
                                input_token_count,
                                output_token_count,
                                total_token_count,
                                request_start_time,
                            )

                        function_response_parts.append(
                            types.Part.from_function_response(
                                name=tool_name,
                                response=tool_result,
                            )
                        )

                    conversation_contents.append(
                        types.Content(
                            role="user",
                            parts=function_response_parts,
                        )
                    )

                else:

                    response_message = (
                        "I reached the reasoning limit. "
                        "Please review your cart or try "
                        "a more specific request."
                    )

            finally:

                await gemini_client.aio.aclose()

            return build_chat_response(
                user_conversation,
                response_message,
                tool_execution_traces,
                input_token_count,
                output_token_count,
                total_token_count,
                request_start_time,
            )
