
from fastapi import FastAPI

from app.api.v1 import api_router
from app.core.config import settings


app = FastAPI(
    title=settings.APP_NAME,
    description="Inventory and Business Intelligence Platform for SMEs",
    version=settings.APP_VERSION,
    debug=settings.DEBUG,
)

app.include_router(
    api_router,
    prefix=settings.API_V1_PREFIX,
)


@app.get("/", tags=["Root"])
async def root():
    return {
        "message": "Welcome to StockPilot API",
        "status": "running",
    }


@app.get("/health", tags=["Health"])
async def health_check():
    return {
        "status": "healthy",
        "service": settings.APP_NAME,
    }
