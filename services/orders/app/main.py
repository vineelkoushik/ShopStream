import uuid
from fastapi import FastAPI, Request
from starlette.middleware.base import BaseHTTPMiddleware
from app.routers import orders
from app.logging_helper import correlation_id_var
app = FastAPI(title="ShopStream Order Service")
class CorrelationMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        req_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
        token = correlation_id_var.set(req_id)
        try:
            response = await call_next(request)
            response.headers["X-Request-ID"] = req_id
            return response
        finally:
            correlation_id_var.reset(token)
app.add_middleware(CorrelationMiddleware)
app.include_router(orders.router)
@app.get("/health")
def health():
    return {"status": "ok"}
