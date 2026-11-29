import json
import logging
import sys
from contextvars import ContextVar
from datetime import datetime, timezone


correlation_id_var: ContextVar[str] = ContextVar(
    "correlation_id",
    default=""
)


class JsonFormatter(logging.Formatter):
    def format(self, record):
        log_data = {
            "time": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "service": record.name,
            "message": record.getMessage(),
            "correlation_id": correlation_id_var.get()
        }

        return json.dumps(log_data)


def setup_logging(service_name: str):
    logger = logging.getLogger(service_name)

    logger.setLevel(logging.INFO)
    logger.propagate = False

    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(JsonFormatter())
        logger.addHandler(handler)

    return logger
