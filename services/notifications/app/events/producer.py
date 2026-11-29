import json

from confluent_kafka import Producer

from app.config import settings
from app.logging_helper import setup_logging


logger = setup_logging("shopstream-notifications")

producer = Producer({
    "bootstrap.servers": settings.KAFKA_BOOTSTRAP
})


def delivery_report(err, msg):
    if err is not None:
        logger.error(
            f"Notification event delivery failed for "
            f"topic {msg.topic()}: {err}"
        )


def publish(topic: str, key: int, event: dict):
    producer.produce(
        topic,
        key=str(key),
        value=json.dumps(event),
        on_delivery=delivery_report
    )

    producer.poll(0)