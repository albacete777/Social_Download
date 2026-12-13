import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

def configure_logging(level: str = "INFO") -> logging.Logger:
    Path("logs").mkdir(exist_ok=True)
    logger = logging.getLogger("socialvault")
    logger.setLevel(getattr(logging, level.upper(), logging.INFO))
    if not logger.handlers:
        fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")
        file_handler = RotatingFileHandler("logs/activity.log", maxBytes=5_000_000, backupCount=5, encoding="utf-8")
        file_handler.setFormatter(fmt)
        error_handler = RotatingFileHandler("logs/errors.log", maxBytes=2_000_000, backupCount=5, encoding="utf-8")
        error_handler.setLevel(logging.ERROR)
        error_handler.setFormatter(fmt)
        logger.addHandler(file_handler)
        logger.addHandler(error_handler)
        console = logging.StreamHandler()
        console.setFormatter(fmt)
        logger.addHandler(console)
    return logger
