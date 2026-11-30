
from fastapi import FastAPI

from backend.routers.metrics import router as metrics_router

app = FastAPI(
    title="Infrastructure Monitoring API",
    description="API for monitoring and managing infrastructure resources.",
    version="1.0.0"
)


app.include_router(metrics_router)


@app.get("/")
def root():
    return {
        "message": "Infrastructure Monitoring API is running"
    }


@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "service": "Infrastructure Monitoring API"
    }
