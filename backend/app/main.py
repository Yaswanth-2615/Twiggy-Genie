
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(
    title="Twiggy Genie API",
    description="AI-powered food ordering platform",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
def root():
    return {
        "application": "Twiggy Genie",
        "version": "0.1.0",
        "status": "running",
    }


@app.get("/api/health")
def health_check():
    return {"status": "healthy"}
