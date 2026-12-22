
import asyncio
import logging
import random

from google import genai
from google.genai import types, errors

from backend.app.agent.configuration import (
    GEMINI_API_KEY,
    GEMINI_MODEL,
    GEMINI_REQUEST_TIMEOUT_MILLISECONDS,
    validate_agent_configuration,
)

from backend.app.agent.system_prompt import (
    GENIE_SYSTEM_PROMPT,
)


# ==========================================================
# GEMINI CONFIGURATION
# ==========================================================

application_logger = logging.getLogger(__name__)

MAXIMUM_GEMINI_REQUEST_ATTEMPTS = 4

INITIAL_RETRY_DELAY_SECONDS = 2

MAXIMUM_RETRY_DELAY_SECONDS = 15

RETRYABLE_HTTP_STATUS_CODES = {
    500,
    502,
    503,
    504,
}


# ==========================================================
# AUTHORIZED AI TOOLS
# ==========================================================

MODEL_ALLOWED_TOOL_NAMES = {
    "search_restaurants",
    "get_menu",
    "add_to_cart",
    "view_cart",
    "preview_order",
    "track_order",
    "update_cart_item",
    "remove_from_cart",
    "clear_cart",
    "list_orders",
}


# ==========================================================
# CUSTOM GEMINI EXCEPTION
# ==========================================================

class GeminiServiceUnavailableError(RuntimeError):
    """
    Raised when Gemini remains unavailable after
    all permitted retry attempts.
    """

    pass


# ==========================================================
# CREATE GEMINI CLIENT
# ==========================================================

def create_gemini_client():

    validate_agent_configuration()

    return genai.Client(
        api_key=GEMINI_API_KEY,
        http_options=types.HttpOptions(
            timeout=GEMINI_REQUEST_TIMEOUT_MILLISECONDS,

            # Disable additional SDK-level retries because
            # this module manages its own retry policy.

            retry_options=types.HttpRetryOptions(
                attempts=1,
            ),
        ),
    )


# ==========================================================
# CONVERT MCP TOOLS INTO GEMINI FUNCTION DECLARATIONS
# ==========================================================

def build_gemini_tool_declarations(
    available_mcp_tools,
):

    function_declarations = []

    for mcp_tool in available_mcp_tools:

        if mcp_tool.name not in MODEL_ALLOWED_TOOL_NAMES:
            continue

        serialized_tool = mcp_tool.model_dump(
            by_alias=True
        )

        tool_input_schema = (
            serialized_tool.get("inputSchema")
            or serialized_tool.get("input_schema")
            or {
                "type": "object",
                "properties": {},
            }
        )

        function_declaration = types.FunctionDeclaration(
            name=mcp_tool.name,
            description=mcp_tool.description or "",
            parameters_json_schema=tool_input_schema,
        )

        function_declarations.append(
            function_declaration
        )

    return [
        types.Tool(
            function_declarations=function_declarations
        )
    ]


# ==========================================================
# CALCULATE EXPONENTIAL RETRY DELAY
# ==========================================================

def calculate_retry_delay_seconds(
    failed_attempt_number: int,
) -> float:

    exponential_retry_delay = (
        INITIAL_RETRY_DELAY_SECONDS
        * (2 ** (failed_attempt_number - 1))
    )

    # Add a small random delay to prevent simultaneous
    # requests from retrying at exactly the same time.

    random_retry_jitter = random.uniform(
        0,
        0.5,
    )

    retry_delay_seconds = min(
        exponential_retry_delay + random_retry_jitter,
        MAXIMUM_RETRY_DELAY_SECONDS,
    )

    return retry_delay_seconds


# ==========================================================
# GENERATE GEMINI RESPONSE WITH AUTOMATIC RETRIES
# ==========================================================

async def generate_gemini_response(
    gemini_client,
    conversation_contents,
    gemini_tool_declarations,
    user_profile_context: str,
):

    generation_configuration = (
        types.GenerateContentConfig(
            system_instruction=(
                GENIE_SYSTEM_PROMPT
                + "\nAuthenticated user profile data:\n"
                + user_profile_context
            ),

            tools=gemini_tool_declarations,

            temperature=0.2,

            automatic_function_calling=(
                types.AutomaticFunctionCallingConfig(
                    disable=True
                )
            ),
        )
    )

    for request_attempt_number in range(
        1,
        MAXIMUM_GEMINI_REQUEST_ATTEMPTS + 1,
    ):

        try:

            application_logger.info(
                "Gemini request attempt %s/%s using model %s",
                request_attempt_number,
                MAXIMUM_GEMINI_REQUEST_ATTEMPTS,
                GEMINI_MODEL,
            )

            gemini_response = (
                await gemini_client.aio.models.generate_content(
                    model=GEMINI_MODEL,
                    contents=conversation_contents,
                    config=generation_configuration,
                )
            )

            application_logger.info(
                "Gemini response received successfully."
            )

            return gemini_response

        except errors.APIError as gemini_api_error:

            http_status_code = getattr(
                gemini_api_error,
                "code",
                None,
            )

            # Do not retry invalid credentials, invalid
            # requests, quota errors or unavailable models.

            if (
                http_status_code
                not in RETRYABLE_HTTP_STATUS_CODES
            ):

                application_logger.error(
                    "Non-retryable Gemini API error: %s",
                    http_status_code,
                )

                raise

            application_logger.warning(
                "Temporary Gemini API failure. "
                "HTTP status: %s. Attempt: %s/%s",
                http_status_code,
                request_attempt_number,
                MAXIMUM_GEMINI_REQUEST_ATTEMPTS,
            )

            # Stop when the maximum number of attempts
            # has been reached.

            if (
                request_attempt_number
                >= MAXIMUM_GEMINI_REQUEST_ATTEMPTS
            ):

                raise GeminiServiceUnavailableError(
                    "Gemini is temporarily unavailable. "
                    "Please try again shortly."
                ) from gemini_api_error

            retry_delay_seconds = (
                calculate_retry_delay_seconds(
                    request_attempt_number
                )
            )

            application_logger.warning(
                "Retrying Gemini in %.2f seconds.",
                retry_delay_seconds,
            )

            # Asynchronous sleep avoids blocking
            # other FastAPI requests.

            await asyncio.sleep(
                retry_delay_seconds
            )

    raise GeminiServiceUnavailableError(
        "Gemini could not complete the request."
    )
