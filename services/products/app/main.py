import uuid
from fastapi import FastAPI, Request
from starlette.middleware.base import BaseHTTPMiddleware
from app.routers import products
from app.logging_helper import correlation_id_var, setup_logging
logger = setup_logging("shopstream-products")
app = FastAPI(title="ShopStream Product Service")
class CorrelationMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
        token = correlation_id_var.set(request_id)
        try:
            response = await call_next(request)
            response.headers["X-Request-ID"] = request_id
            return response
        finally:
            correlation_id_var.reset(token)
app.add_middleware(CorrelationMiddleware)
app.include_router(products.router)
@app.get("/health")
def health():
    logger.info("Health check requested")
    return {"status": "ok"}