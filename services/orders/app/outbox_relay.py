import json
import time

from datetime import datetime, timezone
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models import OutboxEvent
from app.events.producer import producer
from app.logging_helper import setup_logging
from app.logging_helper import correlation_id_var


logger = setup_logging("shopstream-orders")


def relay():
    logger.info("Outbox Relay started. Polling every 1 second.")

    while True:
        db: Session = SessionLocal()

        try:
            stmt = (
                select(OutboxEvent)
                .where(OutboxEvent.published_at.is_(None))
                .limit(10)
                .with_for_update(skip_locked=True)
            )

            events = db.execute(stmt).scalars().all()

            for event in events:
                correlation_id = (
                    event.payload.get("correlation_id")
                    if isinstance(event.payload, dict)
                    else None
                )

                token = correlation_id_var.set(correlation_id or "")

                try:
                    producer.produce(
                        event.topic,
                        key=event.key,
                        value=json.dumps(event.payload)
                    )

                    logger.info(
                        f"Publishing outbox event to topic {event.topic}"
                    )
                finally:
                    correlation_id_var.reset(token)

                event.published_at = datetime.now(timezone.utc)

            db.commit()
            producer.flush()

            if events:
                logger.info(
                    f"Published {len(events)} events from outbox"
                )

        except Exception:
            logger.exception("Outbox relay error")
            db.rollback()

        finally:
            db.close()

        time.sleep(1)


if __name__ == "__main__":
    relay()