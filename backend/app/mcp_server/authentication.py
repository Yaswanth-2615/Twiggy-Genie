
from contextvars import ContextVar

from fastapi import HTTPException
from starlette.datastructures import Headers
from starlette.responses import JSONResponse

from backend.app.security import decode_access_token
from backend.app.database import SessionLocal
from backend.app.models import User


authenticated_access_token: ContextVar[str | None] = (
    ContextVar(
        "authenticated_access_token",
        default=None,
    )
)


class MCPAuthenticationMiddleware:
    """Authenticate every MCP HTTP request."""

    def __init__(self, application):
        self.application = application

    async def __call__(
        self,
        request_scope,
        receive,
        send,
    ):
        if request_scope["type"] != "http":
            await self.application(
                request_scope,
                receive,
                send,
            )
            return

        request_headers = Headers(scope=request_scope)

        authorization_header = request_headers.get(
            "authorization",
            "",
        )

        authorization_scheme, _, access_token = (
            authorization_header.partition(" ")
        )

        if (
            authorization_scheme.lower() != "bearer"
            or not access_token.strip()
        ):
            await self.send_unauthorized_response(
                request_scope,
                receive,
                send,
            )
            return

        access_token = access_token.strip()

        try:
            authenticated_user_id = decode_access_token(
                access_token
            )

            with SessionLocal() as database_session:

                authenticated_user = database_session.get(
                    User,
                    authenticated_user_id,
                )

                if authenticated_user is None:
                    raise HTTPException(
                        status_code=401,
                        detail="Invalid user",
                    )

        except HTTPException:
            await self.send_unauthorized_response(
                request_scope,
                receive,
                send,
            )
            return

        request_token_context = (
            authenticated_access_token.set(access_token)
        )

        try:
            await self.application(
                request_scope,
                receive,
                send,
            )

        finally:
            authenticated_access_token.reset(
                request_token_context
            )

    async def send_unauthorized_response(
        self,
        request_scope,
        receive,
        send,
    ):
        unauthorized_response = JSONResponse(
            status_code=401,
            content={
                "detail": "Valid bearer token required"
            },
            headers={
                "WWW-Authenticate": "Bearer"
            },
        )

        await unauthorized_response(
            request_scope,
            receive,
            send,
        )
