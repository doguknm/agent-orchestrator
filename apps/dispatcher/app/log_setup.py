import logging
import os
from logging.handlers import TimedRotatingFileHandler

LOG_DIR = "/app/logs"
LOG_FILE = os.path.join(LOG_DIR, "dispatcher.log")
_FMT = "%(asctime)s  %(message)s"
_DATE = "%Y-%m-%d %H:%M:%S"


def setup_logging() -> logging.Logger:
    logger = logging.getLogger("dispatcher")
    if logger.handlers:
        return logger

    logger.setLevel(logging.DEBUG)
    formatter = logging.Formatter(_FMT, datefmt=_DATE)

    # stdout — visible in `docker compose logs`
    console = logging.StreamHandler()
    console.setFormatter(formatter)
    logger.addHandler(console)

    # daily rotating file — rotate at midnight, delete previous day immediately
    os.makedirs(LOG_DIR, exist_ok=True)
    file_handler = TimedRotatingFileHandler(
        LOG_FILE,
        when="midnight",
        interval=1,
        backupCount=0,
        encoding="utf-8",
        utc=True,
    )
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    # stop propagation to root logger so we don't double-print
    logger.propagate = False

    return logger


log = setup_logging()
