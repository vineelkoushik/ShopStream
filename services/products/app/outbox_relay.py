import time
import json

from datetime import datetime, timezone
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models import OutboxEvent
from app.events.producer import producer
from app.logging_helper import correlation_id_var, setup_logging


logger = setup_logging("shopstream-products")


def relay():
    logger.info("Product Outbox Relay started. Polling every 1 second...")

    while True:
        db: Session = SessionLocal()

        try:
            stmt = (
                select(OutboxEvent)
                .where(OutboxEvent.published_at.is_(None))
                .order_by(OutboxEvent.id)
                .limit(10)
                .with_for_update(skip_locked=True)
            )

            events = db.execute(stmt).scalars().all()

            if not events:
                db.rollback()
                time.sleep(1)
                continue

            delivery_results = {
                event.id: False for event in events
            }

            for event in events:
                producer.produce(
                    event.topic,
                    key=event.key,
                    value=json.dumps(event.payload),
                    on_delivery=lambda err, msg, event_id=event.id: delivery_results.update(
                        {event_id: err is None}
                    )
                )

            remaining = producer.flush(10)

            if remaining > 0:
                raise RuntimeError(
                    f"{remaining} Kafka messages are still pending delivery"
                )

            if not all(delivery_results.values()):
                raise RuntimeError("One or more Kafka messages failed delivery")

            for event in events:
                event.published_at = datetime.now(timezone.utc)

            db.commit()

            for event in events:
                payload = event.payload or {}
                token = correlation_id_var.set(
                    payload.get("correlation_id") or ""
                )

                try:
                    logger.info(
                        f"Published outbox event {event.id} "
                        f"to {event.topic}"
                    )
                finally:
                    correlation_id_var.reset(token)

        except Exception as e:
            logger.error(f"Product Outbox Relay error: {e}")
            db.rollback()

        finally:
            db.close()

        time.sleep(1)


if __name__ == "__main__":
    relay()