
import asyncio
import json
import logging

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
)

from fastapi.responses import StreamingResponse

from fastapi.security import (
    HTTPBearer,
    HTTPAuthorizationCredentials,
)

from sqlalchemy.orm import Session

from backend.app.database import get_db

from backend.app.models import User, Profile, ChatArchive, utc_now
from backend.app.database import SessionLocal
from sqlalchemy import select
from backend.app.agent.conversation_store import UserConversation, user_conversations, add_text_to_conversation

from backend.app.routers.auth import (
    get_current_user,
)

from backend.app.chat_schemas import (
    ChatRequest,
    ChatResponse,
)

from backend.app.agent.conversation_store import (
    get_user_conversation,
)

from backend.app.agent.genie_agent import (
    run_genie_agent,
)


# ==========================================================
# ROUTER CONFIGURATION
# ==========================================================

router = APIRouter(
    prefix="/api/chat",
    tags=["Genie AI Assistant"],
)

bearer_token_scheme = HTTPBearer()

application_logger = logging.getLogger(__name__)


# ==========================================================
# LOAD AUTHENTICATED USER PROFILE
# ==========================================================

def load_authenticated_user_profile(
    database_session: Session,
    authenticated_user: User,
) -> dict:

    user_profile = database_session.get(
        Profile,
        authenticated_user.id,
    )

    if user_profile is None:

        raise HTTPException(
            status_code=404,
            detail="User profile not found.",
        )

    return {
        "city": user_profile.city,
        "diet": user_profile.diet,
        "allergens": user_profile.allergens,
        "budget": user_profile.budget,
    }


# ==========================================================
# LOAD USER CONVERSATION
# ==========================================================

def load_chat_conversation(
    user_id: str,
    conversation_id: str | None,
):

    try:

        return get_user_conversation(
            user_id,
            conversation_id,
        )

    except LookupError:
        with SessionLocal() as db:
            archive = db.get(ChatArchive, conversation_id)
            if archive is not None and archive.user_id == user_id:
                restored = UserConversation(conversation_id=archive.id, user_id=user_id)
                for message in archive.messages:
                    add_text_to_conversation(restored, 'model' if message['role'] == 'assistant' else 'user', message['text'])
                user_conversations[(user_id, archive.id)] = restored
                return restored
        raise HTTPException(
            status_code=404,
            detail="Conversation not found.",
        )


# ==========================================================
# NORMAL CHAT ENDPOINT
# POST /api/chat
# ==========================================================


def archive_turn(user_id: str, conversation_id: str, question: str, answer: str):
    # Only completed turns are archived. Pending commerce approvals are not persisted.
    try:
        with SessionLocal() as db:
            row = db.get(ChatArchive, conversation_id)
            if row is None:
                row = ChatArchive(id=conversation_id, user_id=user_id, title=question[:100], messages=[])
                db.add(row)
            if row.user_id != user_id:
                return
            row.messages = [*row.messages, {'role': 'user', 'text': question}, {'role': 'assistant', 'text': answer}]
            row.updated_at = utc_now()
            db.commit()
    except Exception:
        # A history write failure must not cause a completed commerce action to be retried.
        application_logger.exception('Unable to archive completed chat turn')

@router.get('/history')
def list_history(authenticated_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(ChatArchive).where(ChatArchive.user_id == authenticated_user.id).order_by(ChatArchive.updated_at.desc()).limit(100)).all()
    return {'conversations': [{'id': row.id, 'title': row.title} for row in rows]}

@router.get('/history/{conversation_id}')
def read_history(conversation_id: str, authenticated_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row = db.get(ChatArchive, conversation_id)
    if row is None or row.user_id != authenticated_user.id:
        raise HTTPException(status_code=404, detail='Conversation not found.')
    live = user_conversations.get((authenticated_user.id, conversation_id))
    pending = bool(live and (live.pending_order_confirmation or live.pending_cancellation_confirmation))
    return {'messages': row.messages, 'requires_confirmation': pending}

@router.post(
    "",
    response_model=ChatResponse,
)
async def chat_with_genie(
    chat_request: ChatRequest,

    authenticated_user: User = Depends(
        get_current_user
    ),

    authentication_credentials: (
        HTTPAuthorizationCredentials
    ) = Depends(bearer_token_scheme),

    database_session: Session = Depends(
        get_db
    ),
):

    user_profile = load_authenticated_user_profile(
        database_session,
        authenticated_user,
    )

    user_conversation = load_chat_conversation(
        authenticated_user.id,
        chat_request.conversation_id,
    )

    try:

        chat_response = await run_genie_agent(
            customer_message=chat_request.message,
            access_token=(
                authentication_credentials.credentials
            ),
            user_conversation=user_conversation,
            user_profile=user_profile,
        )

        archive_turn(authenticated_user.id, user_conversation.conversation_id, chat_request.message, chat_response["message"])
        return chat_response

    except Exception as agent_exception:

        # Log the complete exception traceback.
        # This helps identify Gemini, MCP and agent errors.
        # Do not expose internal errors to the customer.

        application_logger.exception(
            "Genie request failed: %s",
            str(agent_exception),
        )

        raise HTTPException(
            status_code=502,
            detail=(
                "Genie could not complete the request. "
                "Please check the server configuration "
                "and try again."
            ),
        )


# ==========================================================
# STREAMING CHAT ENDPOINT
# POST /api/chat/stream
# ==========================================================

@router.post("/stream")
async def stream_genie_chat(
    chat_request: ChatRequest,

    authenticated_user: User = Depends(
        get_current_user
    ),

    authentication_credentials: (
        HTTPAuthorizationCredentials
    ) = Depends(bearer_token_scheme),

    database_session: Session = Depends(
        get_db
    ),
):

    user_profile = load_authenticated_user_profile(
        database_session,
        authenticated_user,
    )

    user_conversation = load_chat_conversation(
        authenticated_user.id,
        chat_request.conversation_id,
    )

    access_token = (
        authentication_credentials.credentials
    )


    # ======================================================
    # GENERATE SERVER-SENT EVENTS
    # ======================================================

    async def generate_streaming_events():

        streaming_event_queue = asyncio.Queue()


        # --------------------------------------------------
        # PUBLISH STREAMING EVENT
        # --------------------------------------------------

        async def publish_streaming_event(
            event_name: str,
            event_data: dict,
        ):

            await streaming_event_queue.put({
                "event": event_name,
                "data": event_data,
            })


        # --------------------------------------------------
        # EXECUTE THE GENIE AI AGENT
        # --------------------------------------------------

        async def execute_agent_request():

            try:

                chat_response = await run_genie_agent(
                    customer_message=chat_request.message,
                    access_token=access_token,
                    user_conversation=user_conversation,
                    user_profile=user_profile,
                    event_callback=publish_streaming_event,
                )

                archive_turn(authenticated_user.id, user_conversation.conversation_id, chat_request.message, chat_response["message"])
                await publish_streaming_event(
                    "final_response",
                    chat_response,
                )

            except Exception as agent_exception:

                # IMPORTANT DEBUGGING CHANGE:
                # Print the complete exception traceback
                # in the backend terminal.

                application_logger.exception(
                    "Streaming agent failed: %s",
                    str(agent_exception),
                )

                # Return a safe error message to the client.
                # Internal exceptions remain on the server.

                await publish_streaming_event(
                    "error",
                    {
                        "message": (
                            "Genie could not complete "
                            "your request."
                        ),
                    },
                )

            finally:

                # Signal that event generation has finished.

                await streaming_event_queue.put(None)


        # --------------------------------------------------
        # START BACKGROUND AGENT EXECUTION
        # --------------------------------------------------

        agent_execution_task = asyncio.create_task(
            execute_agent_request()
        )

        try:

            # Notify the frontend that the streaming
            # connection has been established.

            yield (
                "event: connected\n"
                "data: "
                + json.dumps({
                    "conversation_id": (
                        user_conversation.conversation_id
                    )
                })
                + "\n\n"
            )


            # ----------------------------------------------
            # STREAM EVENTS TO THE CLIENT
            # ----------------------------------------------

            while True:

                try:

                    streaming_event = (
                        await asyncio.wait_for(
                            streaming_event_queue.get(),
                            timeout=15,
                        )
                    )

                except asyncio.TimeoutError:

                    # Keep the SSE connection alive
                    # while Gemini processes the request.

                    yield ": keep-alive\n\n"

                    continue

                if streaming_event is None:
                    break

                yield (
                    f"event: {streaming_event['event']}\n"
                    "data: "
                    + json.dumps(
                        streaming_event["data"],
                        ensure_ascii=False,
                    )
                    + "\n\n"
                )

        finally:

            # Cancel unfinished agent execution if the
            # streaming connection is closed.

            if not agent_execution_task.done():

                agent_execution_task.cancel()

                await asyncio.gather(
                    agent_execution_task,
                    return_exceptions=True,
                )


    # ======================================================
    # RETURN SSE STREAMING RESPONSE
    # ======================================================

    return StreamingResponse(
        generate_streaming_events(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )
