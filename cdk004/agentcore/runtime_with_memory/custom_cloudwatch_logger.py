import json
import logging
import sys
from typing import Any

class _JsonFormatter(logging.Formatter):
    """Formats all log records as single-line JSON for CloudWatch."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }

        if hasattr(record, "fields"):
            payload.update(record.fields)

        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)

        return json.dumps(payload, default=str)


class CustomCloudWatchLogger:
    """Simple structured logger for Strands agents on Bedrock Runtime."""

    # Noisy underlying AWS/HTTP libraries silenced to WARNING by default
    DEFAULT_QUIET_LOGGERS = ("botocore", "boto3", "urllib3", "httpcore", "httpx", "opentelemetry")

    def __init__(
        self,
        name: str = "strands-agent",
        level: int = logging.INFO,
        default_fields: dict[str, Any] | None = None,
        quiet_loggers: tuple[str, ...] = DEFAULT_QUIET_LOGGERS,
    ):
        self.default_fields = default_fields or {}
        self._configure_root(level, quiet_loggers)
        self.logger = logging.getLogger(name)

    def _configure_root(self, level: int, quiet_loggers: tuple[str, ...]) -> None:
        root = logging.getLogger()

        # Avoid adding duplicate handlers if instantiated more than once
        if not any(
            isinstance(getattr(h, "formatter", None), _JsonFormatter)
            for h in root.handlers
        ):
            handler = logging.StreamHandler(sys.stdout)
            handler.setFormatter(_JsonFormatter())
            root.handlers = [handler]

        root.setLevel(level)

        # Silence noisy third-party SDK logs
        for noisy in quiet_loggers:
            logging.getLogger(noisy).setLevel(logging.WARNING)

    def _log(self, level: int, message: str, **kwargs: Any) -> None:
        exc_info = kwargs.pop("exc_info", False)
        fields = {**self.default_fields, **kwargs}
        self.logger.log(
            level, message, extra={"fields": fields}, exc_info=exc_info
        )

    def info(self, message: str, **kwargs: Any) -> None:
        self._log(logging.INFO, message, **kwargs)

    def warning(self, message: str, **kwargs: Any) -> None:
        self._log(logging.WARNING, message, **kwargs)

    def error(self, message: str, **kwargs: Any) -> None:
        self._log(logging.ERROR, message, **kwargs)

    def debug(self, message: str, **kwargs: Any) -> None:
        self._log(logging.DEBUG, message, **kwargs)
