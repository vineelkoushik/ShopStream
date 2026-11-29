from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models import Notification, ProcessedEvent
from app.logging_helper import setup_logging


logger = setup_logging("shopstream-notifications")


def handle_order_confirmed(event: dict):
    db: Session = SessionLocal()

    try:
        event_id = event["event_id"]

        if db.query(ProcessedEvent).filter(
            ProcessedEvent.event_id == event_id
        ).first():
            logger.info(
                f"Event {event_id} already processed. Skipping."
            )
            return

        order_id = event["order_id"]
        user_id = event["data"]["user_id"]

        notification = Notification(
            user_id=user_id,
            order_id=order_id,
            type="order_confirmed",
            message=f"Your order #{order_id} has been confirmed."
        )

        db.add(notification)
        db.add(ProcessedEvent(event_id=event_id))

        db.commit()

        logger.info(
            f"Notification sent for confirmed order {order_id}, "
            f"user {user_id}"
        )

    except Exception:
        db.rollback()
        logger.exception(
            f"Failed to process confirmed order event "
            f"{event.get('event_id')}"
        )
        raise

    finally:
        db.close()


def handle_order_cancelled(event: dict):
    db: Session = SessionLocal()

    try:
        event_id = event["event_id"]

        if db.query(ProcessedEvent).filter(
            ProcessedEvent.event_id == event_id
        ).first():
            logger.info(
                f"Event {event_id} already processed. Skipping."
            )
            return

        order_id = event["order_id"]
        user_id = event["data"]["user_id"]

        notification = Notification(
            user_id=user_id,
            order_id=order_id,
            type="order_cancelled",
            message=f"Your order #{order_id} has been cancelled."
        )

        db.add(notification)
        db.add(ProcessedEvent(event_id=event_id))

        db.commit()

        logger.info(
            f"Notification sent for cancelled order {order_id}, "
            f"user {user_id}"
        )

    except Exception:
        db.rollback()
        logger.exception(
            f"Failed to process cancelled order event "
            f"{event.get('event_id')}"
        )
        raise

    finally:
        db.close()


def route_event(event: dict):
    event_type = event.get("event_type")

    if event_type == "order.confirmed":
        handle_order_confirmed(event)

    elif event_type == "order.cancelled":
        handle_order_cancelled(event)

    else:
        logger.warning(
            f"Unsupported notification event type: {event_type}"
        )