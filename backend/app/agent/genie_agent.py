import json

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

from backend.app.agent.cancellation import (
    handle_order_cancellation,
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


from backend.app.agent.conversation_preferences import (
    update_conversation_preferences,
    build_effective_customer_preferences,
)
from backend.app.agent.tool_guardrails import (
    execute_guarded_tool,
    filter_discovery_tool_result,
    validate_cart_preferences,
    build_guardrail_failure,
)


# ==========================================================
# EXECUTE MCP TOOL WITH PERFORMANCE TRACKING
# ==========================================================

async def execute_traced_tool(
    mcp_client_session,
    tool_name: str,
    tool_arguments: dict,
    tool_execution_traces: list,
    event_callback=None,
    effective_customer_preferences=None,
) -> dict:

    if len(tool_execution_traces) >= AGENT_MAXIMUM_TOOL_CALLS:
        return build_guardrail_failure(["Tool execution limit reached."])

    tool_start_time = perf_counter()

    # Notify the streaming client that a tool has started.

    if event_callback:
        await event_callback(
            "tool_started",
            {
                "tool_name": tool_name,
                "arguments": tool_arguments,
            },
        )

    # Execute the actual authenticated MCP tool.

    tool_result = await execute_mcp_tool(
        mcp_client_session,
        tool_name,
        tool_arguments,
    )

    if effective_customer_preferences is not None:
        tool_result = filter_discovery_tool_result(
            tool_name, tool_result, effective_customer_preferences
        )
        if tool_name == "preview_order" and tool_result["success"]:
            validation_errors = validate_cart_preferences(
                tool_result["data"]["cart"], effective_customer_preferences
            )
            if validation_errors:
                tool_result = build_guardrail_failure(validation_errors)

    # Record tool execution performance.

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

    # Notify the streaming client that the tool has completed.

    if event_callback:
        await event_callback(
            "tool_completed",
            {
                **tool_execution_trace,
                "result": tool_result,
            },
        )

    return tool_result


# ==========================================================
# TRUSTED ORDER PLACEMENT CONFIRMATION CONTROLLER
# ==========================================================

async def handle_pending_order_confirmation(
    customer_message: str,
    user_conversation: UserConversation,
    mcp_client_session,
    tool_execution_traces: list,
    event_callback=None,
    effective_customer_preferences=None,
) -> str | None:

    pending_confirmation = (
        user_conversation.pending_order_confirmation
    )

    # Prevent placement when no valid preview exists.

    if pending_confirmation is None:

        if is_explicit_order_approval(
            customer_message
        ):
            return (
                "There is no pending order preview. "
                "Please request an order preview first."
            )

        return None

    # Handle customer rejection.

    if is_explicit_order_rejection(
        customer_message
    ):

        user_conversation.pending_order_confirmation = None

        return (
            "I have not placed your order. "
            "Your cart is still available."
        )

    # Any unrelated request invalidates the previous
    # order placement confirmation.

    if not is_explicit_order_approval(
        customer_message
    ):

        user_conversation.pending_order_confirmation = None

        return None

    # Reject expired order confirmations.

    if has_confirmation_expired(
        pending_confirmation
    ):

        user_conversation.pending_order_confirmation = None

        return (
            "Your order preview has expired. "
            "Please request a new preview."
        )

    # Retrieve the latest cart before placing the order.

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

    # Verify that the cart has not changed since
    # the customer reviewed the order preview.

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

    if effective_customer_preferences is not None:
        validation_errors = validate_cart_preferences(
            current_cart, effective_customer_preferences
        )
        if validation_errors:
            user_conversation.pending_order_confirmation = None
            return "Order not placed. " + " ".join(validation_errors)

    if has_confirmation_expired(pending_confirmation):
        user_conversation.pending_order_confirmation = None
        return "Your order preview has expired. Please request a new preview."

    # Orders above Rs. 2000 require two separate
    # explicit customer confirmations.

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

    # Consume the local confirmation before placement.
    # This prevents repeated chat confirmations.
    #
    # The Commerce API independently validates and
    # consumes the database confirmation ID.

    user_conversation.pending_order_confirmation = None

    # Only the trusted Python controller can execute
    # the place_order tool.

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

    # Return a deterministic success message based
    # on the actual Commerce API response.

    return (
        "Your order has been placed successfully!\n\n"
        f"Order ID: {placed_order['order_id']}\n"
        f"Total: ₹{placed_order['total']:.2f}\n"
        f"Status: {placed_order['status']}\n"
        "Estimated delivery: "
        f"{placed_order['estimated_delivery_minutes']} "
        "minutes."
    )


# ==========================================================
# BUILD FINAL CHAT RESPONSE
# ==========================================================

def build_chat_response(
    user_conversation: UserConversation,
    response_message: str,
    tool_execution_traces: list,
    input_token_count: int,
    output_token_count: int,
    total_token_count: int,
    request_start_time: float,
) -> dict:

    # Save the assistant response in conversation history.

    add_text_to_conversation(
        user_conversation,
        "model",
        response_message,
    )

    # Check both types of pending confirmations.

    requires_customer_confirmation = (
        user_conversation.pending_order_confirmation
        is not None
        or
        user_conversation.pending_cancellation_confirmation
        is not None
    )

    response_time_milliseconds = round(
        (perf_counter() - request_start_time) * 1000,
        2,
    )

    return {
        "conversation_id": (
            user_conversation.conversation_id
        ),
        "message": response_message,
        "tool_executions": tool_execution_traces,
        "requires_confirmation": (
            requires_customer_confirmation
        ),
        "input_tokens": input_token_count,
        "output_tokens": output_token_count,
        "total_tokens": total_token_count,
        "response_time_milliseconds": (
            response_time_milliseconds
        ),
    }


# ==========================================================
# MAIN GENIE AI AGENT
# ==========================================================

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

    # Prevent simultaneous requests from modifying
    # the same conversation state.

    async with user_conversation.conversation_lock:

        # Save the latest customer message.

        add_text_to_conversation(
            user_conversation,
            "user",
            customer_message,
        )

        update_conversation_preferences(
            user_conversation.preferences, customer_message
        )
        effective_customer_preferences = build_effective_customer_preferences(
            user_profile, user_conversation.preferences
        )
        previous_order_confirmation = user_conversation.pending_order_confirmation
        previous_cancellation_confirmation = user_conversation.pending_cancellation_confirmation

        async def execute_preference_aware_tool(
            mcp_client_session, tool_name, tool_arguments,
            tool_execution_traces, event_callback=None,
        ):
            return await execute_traced_tool(
                mcp_client_session, tool_name, tool_arguments,
                tool_execution_traces, event_callback,
                effective_customer_preferences,
            )

        # Create an authenticated MCP client session.
        # Every tool call uses the current user's token.

        async with create_authenticated_mcp_session(
            access_token
        ) as mcp_client_session:

            # ==============================================
            # STEP 1: TRUSTED CANCELLATION CONTROLLER
            # ==============================================

            # Cancellation must be checked before order
            # placement confirmation.
            #
            # This prevents a cancellation approval
            # from being interpreted as placement approval.

            cancellation_response = (
                await handle_order_cancellation(
                    customer_message,
                    user_conversation,
                    mcp_client_session,
                    tool_execution_traces,
                    execute_traced_tool,
                    event_callback,
                )
            )

            if cancellation_response is not None:

                return build_chat_response(
                    user_conversation,
                    cancellation_response,
                    tool_execution_traces,
                    input_token_count,
                    output_token_count,
                    total_token_count,
                    request_start_time,
                )

            # ==============================================
            # STEP 2: TRUSTED PLACEMENT CONTROLLER
            # ==============================================

            confirmation_response = (
                await handle_pending_order_confirmation(
                    customer_message,
                    user_conversation,
                    mcp_client_session,
                    tool_execution_traces,
                    event_callback,
                    effective_customer_preferences,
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

            # Explicit checkout UI action bypasses model tool selection, never approval.
            if customer_message.strip().casefold() == "preview my order. do not place it yet.":
                result = await execute_preference_aware_tool(
                    mcp_client_session, "preview_order", {}, tool_execution_traces, event_callback
                )
                if result.get("success"):
                    preview = result["data"]
                    user_conversation.pending_cancellation_confirmation = None
                    user_conversation.pending_order_confirmation = build_pending_order_confirmation(preview)
                    answer = format_order_preview_message(preview)
                else:
                    answer = "Unable to preview your order. " + str(result.get("error", "Check your cart and delivery address."))
                return build_chat_response(user_conversation, answer, tool_execution_traces,
                    input_token_count, output_token_count, total_token_count, request_start_time)

            # ==============================================
            # STEP 3: DISCOVER AVAILABLE MCP TOOLS
            # ==============================================

            available_mcp_tools = (
                await discover_mcp_tools(
                    mcp_client_session
                )
            )

            available_tool_names = {
                available_tool.name
                for available_tool in available_mcp_tools
            }

            # Convert authorized MCP tool schemas
            # into Gemini function declarations.
            #
            # place_order and cancel_order must remain
            # excluded from direct Gemini control.

            gemini_tool_declarations = (
                build_gemini_tool_declarations(
                    available_mcp_tools
                )
            )

            # ==============================================
            # STEP 4: PREPARE CUSTOMER PROFILE CONTEXT
            # ==============================================

            user_profile_context = json.dumps(
                effective_customer_preferences, default=str
            )
            confirmation_was_interrupted = (
                previous_order_confirmation is not None
                or previous_cancellation_confirmation is not None
            )

            if confirmation_was_interrupted:
                user_profile_context += (
                    "\nPrevious confirmation was withdrawn. No transaction "
                    "was authorized by this message. Do not request approval "
                    "unless a new preview is successfully created."
                )

            # Copy existing conversation history.

            conversation_contents = list(
                user_conversation.conversation_history
            )

            executed_tool_count = 0
            last_guardrail_error = None

            # ==============================================
            # STEP 5: INITIALIZE GEMINI CLIENT
            # ==============================================

            gemini_client = create_gemini_client()

            try:

                # ==========================================
                # STEP 6: AGENT REASONING LOOP
                # ==========================================

                for reasoning_round in range(
                    AGENT_MAXIMUM_TOOL_CALLS + 1
                ):

                    # Generate a Gemini response.
                    # Retry handling is implemented
                    # inside gemini_client.py.

                    gemini_response = (
                        await generate_gemini_response(
                            gemini_client,
                            conversation_contents,
                            gemini_tool_declarations,
                            user_profile_context,
                        )
                    )

                    # ======================================
                    # STEP 7: RECORD TOKEN USAGE
                    # ======================================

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

                    # Handle an empty Gemini response.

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

                    # Preserve the complete model content,
                    # including function calls and any
                    # Gemini thought signatures.

                    conversation_contents.append(
                        model_content
                    )

                    # ======================================
                    # STEP 8: EXTRACT REQUESTED TOOL CALLS
                    # ======================================

                    requested_function_calls = [
                        response_part.function_call
                        for response_part in (
                            model_content.parts or []
                        )
                        if response_part.function_call
                        is not None
                    ]

                    # If Gemini does not request any tools,
                    # use its final natural-language response.

                    if not requested_function_calls:

                        response_message = (
                            gemini_response.text
                            or "How can I help you?"
                        )

                        break

                    function_response_parts = []

                    # ======================================
                    # STEP 9: EXECUTE AUTHORIZED MCP TOOLS
                    # ======================================

                    for requested_function_call in (
                        requested_function_calls
                    ):

                        # Prevent unlimited tool execution.

                        if (
                            max(executed_tool_count, len(tool_execution_traces))
                            >= AGENT_MAXIMUM_TOOL_CALLS
                        ):

                            return build_chat_response(
                                user_conversation,
                                (
                                    "I reached the tool "
                                    "execution limit. "
                                    "Please review your cart."
                                ),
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

                        # ==================================
                        # TOOL AUTHORIZATION GUARDRAIL
                        # ==================================

                        # Explicitly block sensitive tools,
                        # even if the model attempts to
                        # generate an unauthorized call.

                        if (
                            tool_name in {
                                "place_order",
                                "cancel_order",
                            }
                            or tool_name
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
                                await execute_guarded_tool(
                                    mcp_client_session,
                                    tool_name,
                                    tool_arguments,
                                    tool_execution_traces,
                                    effective_customer_preferences,
                                    execute_preference_aware_tool,
                                    event_callback,
                                )
                            )

                        if not tool_result["success"] and tool_result.get("validation_errors"):
                            last_guardrail_error = tool_result["error"]

                        # ==================================
                        # STEP 10: HANDLE ORDER PREVIEW
                        # ==================================

                        if (
                            tool_name == "preview_order"
                            and tool_result["success"]
                        ):

                            order_preview = (
                                tool_result["data"]
                            )

                            # Ensure placement and
                            # cancellation confirmations
                            # cannot remain active together.

                            user_conversation.pending_cancellation_confirmation = None

                            # Save the valid order preview
                            # for explicit customer approval.

                            user_conversation.pending_order_confirmation = (
                                build_pending_order_confirmation(
                                    order_preview
                                )
                            )

                            # Stop immediately after preview.
                            #
                            # The model cannot place an order
                            # during the same request.
                            #
                            # A separate customer message
                            # must authorize placement.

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

                        # ==================================
                        # STEP 11: RETURN TOOL DATA TO GEMINI
                        # ==================================

                        function_response_parts.append(
                            types.Part.from_function_response(
                                name=tool_name,
                                response=tool_result,
                            )
                        )

                    # Gemini receives actual MCP results
                    # and continues its reasoning process.

                    conversation_contents.append(
                        types.Content(
                            role="user",
                            parts=function_response_parts,
                        )
                    )

                else:

                    # Handle the reasoning limit safely.

                    response_message = (
                        "I reached the reasoning limit. "
                        "Please review your cart or try "
                        "a more specific request."
                    )

            finally:

                # Always release the Gemini async client,
                # including when an exception occurs.

                await gemini_client.aio.aclose()

            # ==============================================
            # STEP 12: RETURN FINAL RESPONSE
            # ==============================================

            if last_guardrail_error:
                response_message = (
                    "A requested operation was blocked: " + last_guardrail_error
                    + "\n\n" + response_message
                )
            if confirmation_was_interrupted:
                successful_tool_names = list(dict.fromkeys(
                    execution["tool_name"]
                    for execution in tool_execution_traces
                    if execution["success"]
                ))
                response_message = (
                    "Your previous confirmation is no longer active. "
                    "No order was placed or cancelled by that confirmation. "
                    "Request a fresh order preview before approving placement."
                )
                if successful_tool_names:
                    response_message += (
                        "\n\nCompleted tools: "
                        + ", ".join(successful_tool_names)
                        + ". Review your current cart before continuing."
                    )
                if last_guardrail_error:
                    response_message += (
                        "\n\nA requested operation was blocked: "
                        + last_guardrail_error
                    )

            return build_chat_response(
                user_conversation,
                response_message,
                tool_execution_traces,
                input_token_count,
                output_token_count,
                total_token_count,
                request_start_time,
            )
