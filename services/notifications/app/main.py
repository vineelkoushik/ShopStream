import uuid
from fastapi import FastAPI, Request
from app.routers.notifications import router as notifications_router
from app.logging_helper import correlation_id_var, setup_logging
logger = setup_logging("shopstream-notifications")
app = FastAPI(
    title="ShopStream Notification Service",
    version="1.0.0"
)
@app.middleware("http")
async def correlation_middleware(request: Request, call_next):
    request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
    token = correlation_id_var.set(request_id)
    try:
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        return response
    finally:
        correlation_id_var.reset(token)
app.include_router(notifications_router)
@app.get("/health")
def health_check():
    logger.info("Notification service health check requested")
    return {
        "status": "healthy",
        "service": "notification"
    }