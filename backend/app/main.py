
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.app.routers.auth import router as auth_router
from backend.app.routers.catalog import router as catalog_router
from backend.app.routers.cart import router as cart_router
from backend.app.routers.orders import router as orders_router




app = FastAPI(
    title="Twiggy Genie API",
    description="AI-powered food ordering platform",
    version="0.2.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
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
        "version": "0.2.0",
        "status": "running",
    }


@app.get("/api/health")
def health_check():
    return {"status": "healthy"}
