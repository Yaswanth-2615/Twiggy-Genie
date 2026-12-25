
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from backend.app.database import engine
from sqlalchemy import text

from fastapi.middleware.cors import (
    CORSMiddleware,
)

from backend.app.routers.auth import (
    router as auth_router,
)

from backend.app.routers.catalog import (
    router as catalog_router,
)

from backend.app.routers.cart import (
    router as cart_router,
)

from backend.app.routers.orders import (
    router as orders_router,
)

from backend.app.routers.chat import (
    router as chat_router,
)

from backend.app.mcp_server.server import (
    twiggy_mcp_server,
    authenticated_mcp_application,
)


@asynccontextmanager
async def application_lifespan(
    application: FastAPI,
):

    # Idempotent, additive migration for existing PostgreSQL databases.
    with engine.begin() as connection:
        connection.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS failed_login_attempts INTEGER NOT NULL DEFAULT 0"))
        connection.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS locked_until TIMESTAMP WITH TIME ZONE"))

    async with (
        twiggy_mcp_server.session_manager.run()
    ):

        yield


app = FastAPI(
    title="Twiggy Genie API",
    version="0.6.0",
    description=(
        "AI-powered food ordering platform "
        "using Gemini, MCP and PostgreSQL."
    ),
    lifespan=application_lifespan,
)


# Local and production CORS configuration

allowed_origins = [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
]

allowed_origins.extend(
    origin.strip()
    for origin in os.getenv("CORS_ORIGINS", "").split(",")
    if origin.strip()
)


app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Application routers

app.include_router(auth_router)

app.include_router(catalog_router)

app.include_router(cart_router)

app.include_router(orders_router)

app.include_router(chat_router)


@app.get("/")
def application_home():

    return {
        "application": "Twiggy Genie",
        "status": "running",
        "mcp_endpoint": "/mcp",
        "chat_endpoint": "/api/chat",
        "streaming_endpoint": "/api/chat/stream",
    }


@app.get("/api/health")
def health_check():

    return {
        "status": "healthy",
    }


# Mount authenticated MCP application

app.mount(
    "/",
    authenticated_mcp_application,
)
