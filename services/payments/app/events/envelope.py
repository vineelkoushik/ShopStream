import uuid
from datetime import datetime, timezone

from app.logging_helper import correlation_id_var


def build_event(
    event_type: str,
    order_id: int,
    data: dict,
    correlation_id: str | None = None
) -> dict:
    resolved_correlation_id = (
        correlation_id
        or correlation_id_var.get()
        or str(uuid.uuid4())
    )

    return {
        "event_id": str(uuid.uuid4()),
        "event_type": event_type,
        "occurred_at": datetime.now(timezone.utc).isoformat(),
        "correlation_id": resolved_correlation_id,
        "order_id": order_id,
        "version": 1,
        "data": data
    }