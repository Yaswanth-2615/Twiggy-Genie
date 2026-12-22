
import os

from pathlib import Path
from dotenv import dotenv_values


PROJECT_ROOT_DIRECTORY = Path(__file__).resolve().parents[3]

environment_configuration = {
    **dotenv_values(PROJECT_ROOT_DIRECTORY / ".env"),
    **os.environ,
}


GEMINI_API_KEY = environment_configuration.get(
    "GEMINI_API_KEY",
    "",
)

GEMINI_MODEL = environment_configuration.get(
    "GEMINI_MODEL",
    "gemini-2.5-flash",
)

MCP_SERVER_URL = environment_configuration.get(
    "MCP_SERVER_URL",
    "http://127.0.0.1:8000/mcp",
)

AGENT_MAXIMUM_TOOL_CALLS = int(
    environment_configuration.get(
        "AGENT_MAXIMUM_TOOL_CALLS",
        "12",
    )
)

AGENT_MAXIMUM_HISTORY_MESSAGES = int(
    environment_configuration.get(
        "AGENT_MAXIMUM_HISTORY_MESSAGES",
        "30",
    )
)

HIGH_VALUE_ORDER_THRESHOLD = 2000

MCP_REQUEST_TIMEOUT_SECONDS = 30

GEMINI_REQUEST_TIMEOUT_MILLISECONDS = 60000


def validate_agent_configuration() -> None:
    if not GEMINI_API_KEY:
        raise RuntimeError(
            "GEMINI_API_KEY is missing from the .env file."
        )

    if GEMINI_API_KEY == "your_actual_api_key_here":
        raise RuntimeError(
            "Replace the placeholder with your Gemini API key."
        )

    if AGENT_MAXIMUM_TOOL_CALLS < 1:
        raise RuntimeError(
            "Maximum tool calls must be greater than zero."
        )
