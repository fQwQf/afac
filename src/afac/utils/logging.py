import logging
import sys
from pathlib import Path

from loguru import logger

from afac.config import settings


def setup_logging() -> None:
    settings.LOG_DIR.mkdir(parents=True, exist_ok=True)
    log_path = settings.LOG_DIR / "afac.log"

    logger.remove()
    logger.add(
        sys.stderr,
        level="INFO",
        format="{time:YYYY-MM-DD HH:mm:ss} | {level} | {message}",
    )
    logger.add(
        log_path,
        level="DEBUG",
        rotation="100 MB",
        retention="7 days",
        serialize=True,
    )

    logging.basicConfig(handlers=[InterceptHandler()], level=logging.INFO)


class InterceptHandler(logging.Handler):
    def emit(self, record: logging.LogRecord) -> None:
        logger.opt(depth=1, exception=record.exc_info).log(
            record.levelname, record.getMessage()
        )
