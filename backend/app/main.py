
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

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

from backend.app.mcp_server.server import (
    twiggy_mcp_server,
    authenticated_mcp_application,
)


@asynccontextmanager
async def application_lifespan(application: FastAPI):
    """Start and stop the MCP session manager."""

    async with twiggy_mcp_server.session_manager.run():
        yield


app = FastAPI(
    title="Twiggy Genie API",
    version="0.5.0",
    description=(
        "AI-powered food ordering platform "
        "with remote MCP tools"
    ),
    lifespan=application_lifespan,
)


app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


app.include_router(auth_router)
app.include_router(catalog_router)
app.include_router(cart_router)
app.include_router(orders_router)


@app.get("/")
def root():
    return {
        "application": "Twiggy Genie",
        "status": "running",
        "mcp_endpoint": "/mcp",
    }


@app.get("/api/health")
def health_check():
    return {
        "status": "healthy"
    }


# Mount MCP after registering the regular API routes.
app.mount(
    "/",
    authenticated_mcp_application,
)
