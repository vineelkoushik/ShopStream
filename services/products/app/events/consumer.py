import json
import signal
import time

from confluent_kafka import Consumer, KafkaError, Producer

from app.config import settings
from app.logging_helper import correlation_id_var, setup_logging


logger = setup_logging("shopstream-products")


class BaseConsumer:
    def __init__(self, group_id: str, topics: list[str]):
        self.consumer = Consumer({
            "bootstrap.servers": settings.KAFKA_BOOTSTRAP,
            "group.id": group_id,
            "auto.offset.reset": "earliest",
            "enable.auto.commit": False,
        })

        self.producer = Producer({
            "bootstrap.servers": settings.KAFKA_BOOTSTRAP
        })

        self.consumer.subscribe(topics)
        self.running = True

        signal.signal(signal.SIGINT, self.shutdown)
        signal.signal(signal.SIGTERM, self.shutdown)

    def shutdown(self, signum, frame):
        logger.info("Shutting down consumer")
        self.running = False

    def publish_to_dlq(self, msg):
        dlq_topic = f"{msg.topic()}.dlq"
        delivery_result = {"delivered": False, "error": None}

        def on_delivery(err, delivered_msg):
            if err:
                delivery_result["error"] = err
            else:
                delivery_result["delivered"] = True

        self.producer.produce(
            topic=dlq_topic,
            key=msg.key(),
            value=msg.value(),
            callback=on_delivery,
        )

        remaining = self.producer.flush(10)

        if remaining > 0:
            raise RuntimeError("DLQ delivery timed out")

        if delivery_result["error"]:
            raise RuntimeError(
                f"DLQ delivery failed: {delivery_result['error']}"
            )

        if not delivery_result["delivered"]:
            raise RuntimeError("DLQ delivery was not confirmed")

        logger.info(f"Message successfully published to {dlq_topic}")

    def start(self, handler_func):
        logger.info("Consumer started. Listening...")

        try:
            while self.running:
                msg = self.consumer.poll(1.0)

                if msg is None:
                    continue

                if msg.error():
                    if msg.error().code() == KafkaError._PARTITION_EOF:
                        continue

                    logger.error(f"Consumer error: {msg.error()}")
                    continue

                event = None
                token = None
                success = False

                try:
                    for attempt in range(3):
                        try:
                            event = json.loads(msg.value())

                            if isinstance(event, dict) and token is None:
                                token = correlation_id_var.set(
                                    event.get("correlation_id") or ""
                                )

                            handler_func(event)
                            success = True
                            break

                        except Exception as e:
                            logger.error(
                                f"Attempt {attempt + 1} failed: {e}"
                            )

                            if attempt < 2:
                                wait_time = 2 ** attempt

                                logger.warning(
                                    f"Retrying after {wait_time} seconds"
                                )

                                time.sleep(wait_time)

                    if success:
                        try:
                            self.consumer.commit(
                                message=msg,
                                asynchronous=False,
                            )

                            logger.info(
                                "Message processed successfully. "
                                "Offset committed."
                            )

                        except Exception as e:
                            logger.error(f"Offset commit failed: {e}")
                            self.running = False
                            break

                    else:
                        logger.error(
                            f"Moving failed message to {msg.topic()}.dlq"
                        )

                        try:
                            self.publish_to_dlq(msg)

                            self.consumer.commit(
                                message=msg,
                                asynchronous=False,
                            )

                            logger.info(
                                "Original offset committed after DLQ delivery."
                            )

                        except Exception as e:
                            logger.error(
                                f"DLQ handling failed: {e}. "
                                "Stopping consumer without committing offset."
                            )

                            self.running = False
                            break

                finally:
                    if token is not None:
                        correlation_id_var.reset(token)

        finally:
            self.consumer.close()
            logger.info("Consumer closed.")