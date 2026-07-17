"""Structured logging configuration for the OpenAI Agents SDK Framework.

This module provides logging formatters for both human-readable console output
and structured JSON output. It exposes a setup function to configure python's
built-in logging system.
"""

import json
import logging
import sys
from datetime import datetime, timezone
from typing import Any, Dict, Optional

# Color codes for colorized terminal output
COLOR_CODES = {
    "DEBUG": "\033[36m",  # Cyan
    "INFO": "\033[32m",  # Green
    "WARNING": "\033[33m",  # Yellow
    "ERROR": "\033[31m",  # Red
    "CRITICAL": "\033[41m\033[37m",  # White on Red background
    "RESET": "\033[0m",  # Reset formatting
}


class JSONFormatter(logging.Formatter):
    """JSON log formatter for production log ingestion systems."""

    def format(self, record: logging.LogRecord) -> str:
        """Format the log record as a structured JSON string.

        Args:
            record: The logging LogRecord to format.

        Returns:
            str: JSON serialized log record.
        """
        log_data: Dict[str, Any] = {
            "timestamp": datetime.fromtimestamp(record.created, tz=timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "filename": record.filename,
            "line": record.lineno,
        }

        # Include exceptions if present
        if record.exc_info:
            log_data["exception"] = self.formatException(record.exc_info)

        # Merge standard log extra attributes if passed via extra={}
        # Exclude internal logging record attributes
        reserved_attrs = {
            "args",
            "asctime",
            "created",
            "exc_info",
            "exc_text",
            "filename",
            "funcName",
            "levelname",
            "levelno",
            "lineno",
            "module",
            "msecs",
            "message",
            "msg",
            "name",
            "pathname",
            "process",
            "processName",
            "relativeCreated",
            "stack_info",
            "thread",
            "threadName",
        }

        extra_data = {k: v for k, v in record.__dict__.items() if k not in reserved_attrs}
        if extra_data:
            log_data["context"] = extra_data

        return json.dumps(log_data, default=str)


class ConsoleColorFormatter(logging.Formatter):
    """Clean, human-readable terminal log formatter with level-specific colorizing."""

    def format(self, record: logging.LogRecord) -> str:
        """Format the log record into a colorized, human-readable string.

        Args:
            record: The logging LogRecord to format.

        Returns:
            str: Formatted log string.
        """
        timestamp = datetime.fromtimestamp(record.created, tz=timezone.utc).strftime("%H:%M:%S")
        level_color = COLOR_CODES.get(record.levelname, COLOR_CODES["RESET"])
        reset_color = COLOR_CODES["RESET"]

        # Base message format
        msg = f"[{timestamp}] {level_color}{record.levelname:<8}{reset_color} | {record.getMessage()}"

        # Capture extra fields passed to the record
        reserved_attrs = {
            "args",
            "asctime",
            "created",
            "exc_info",
            "exc_text",
            "filename",
            "funcName",
            "levelname",
            "levelno",
            "lineno",
            "module",
            "msecs",
            "message",
            "msg",
            "name",
            "pathname",
            "process",
            "processName",
            "relativeCreated",
            "stack_info",
            "thread",
            "threadName",
        }

        extra_data = {k: v for k, v in record.__dict__.items() if k not in reserved_attrs}
        if extra_data:
            msg += f" | context={extra_data}"

        # Include traceback details if an exception is caught
        if record.exc_info:
            exc_text = self.formatException(record.exc_info)
            msg += f"\n{exc_text}"

        return msg


def setup_logging(log_level: str = "INFO", log_format: str = "console") -> None:
    """Configures the logging library with the specified formats and levels.

    Args:
        log_level: Severity level (e.g. 'DEBUG', 'INFO', 'WARNING').
        log_format: Formatter configuration: 'console' or 'json'.
    """
    root_logger = logging.getLogger()

    # Clear existing handlers to avoid duplicate log outputs
    for handler in root_logger.handlers[:]:
        root_logger.removeHandler(handler)

    # Standard error output stream handler
    stream_handler = logging.StreamHandler(sys.stderr)

    if log_format.lower() == "json":
        stream_handler.setFormatter(JSONFormatter())
    else:
        stream_handler.setFormatter(ConsoleColorFormatter())

    # Set root logger level
    numeric_level = getattr(logging, log_level.upper(), logging.INFO)
    root_logger.setLevel(numeric_level)
    root_logger.addHandler(stream_handler)

    # Suppress verbose default library logging unless debug is specified
    if log_level.upper() != "DEBUG":
        logging.getLogger("openai").setLevel(logging.WARNING)
        logging.getLogger("httpcore").setLevel(logging.WARNING)
        logging.getLogger("httpx").setLevel(logging.WARNING)
        logging.getLogger("mcp").setLevel(logging.WARNING)


def get_logger(name: str) -> logging.Logger:
    """Retrieve or create a logger instance pre-scoped by name.

    Args:
        name: Name identifier of the logging scope.

    Returns:
        logging.Logger: The configured Logger instance.
    """
    return logging.getLogger(name)
