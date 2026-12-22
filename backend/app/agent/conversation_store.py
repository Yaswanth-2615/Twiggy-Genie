
import asyncio

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from uuid import uuid4

from google.genai import types

from backend.app.agent.configuration import (
    AGENT_MAXIMUM_HISTORY_MESSAGES,
)

from backend.app.agent.cancellation import (
    PendingCancellationConfirmation,
)


@dataclass
class PendingOrderConfirmation:

    confirmation_id: str

    order_total: Decimal

    expires_at: datetime

    cart_version: int

    requires_high_value_confirmation: bool

    first_confirmation_received: bool = False


@dataclass
class ConversationPreferences:

    requested_budget: Decimal | None = None

    temporary_dietary_preference: str | None = None

    additional_allergen_restrictions: set[str] = field(
        default_factory=set
    )


@dataclass
class UserConversation:

    conversation_id: str

    user_id: str

    conversation_history: list[types.Content] = field(
        default_factory=list
    )

    pending_order_confirmation: (
        PendingOrderConfirmation | None
    ) = None

    pending_cancellation_confirmation: (
        PendingCancellationConfirmation | None
    ) = None

    conversation_lock: asyncio.Lock = field(
        default_factory=asyncio.Lock
    )

    preferences: ConversationPreferences = field(
        default_factory=ConversationPreferences
    )


user_conversations: dict[
    tuple[str, str],
    UserConversation,
] = {}


def create_conversation(
    user_id: str,
) -> UserConversation:

    conversation_id = str(uuid4())

    user_conversation = UserConversation(
        conversation_id=conversation_id,
        user_id=user_id,
    )

    user_conversations[
        (user_id, conversation_id)
    ] = user_conversation

    return user_conversation


def get_user_conversation(
    user_id: str,
    conversation_id: str | None,
) -> UserConversation:

    if conversation_id is None:

        return create_conversation(user_id)

    conversation_key = (
        user_id,
        conversation_id,
    )

    user_conversation = user_conversations.get(
        conversation_key
    )

    if user_conversation is None:

        raise LookupError(
            "Conversation not found."
        )

    return user_conversation


def add_text_to_conversation(
    user_conversation: UserConversation,
    message_role: str,
    message_text: str,
) -> None:

    user_conversation.conversation_history.append(
        types.Content(
            role=message_role,
            parts=[
                types.Part.from_text(
                    text=message_text
                )
            ],
        )
    )

    if len(
        user_conversation.conversation_history
    ) > AGENT_MAXIMUM_HISTORY_MESSAGES:

        user_conversation.conversation_history = (
            user_conversation.conversation_history[
                -AGENT_MAXIMUM_HISTORY_MESSAGES:
            ]
        )
