import logging

from app.core.config import APP_NAME

logger = logging.getLogger(APP_NAME)
if not logger.handlers:
    handler = logging.StreamHandler()
    handler.setFormatter(
        logging.Formatter(
            "%(asctime)s - %(name)s - %(levelname)s - %(filename)s:%(lineno)d - %(message)s"
        ),
    )
    logger.addHandler(handler)
logger.setLevel(logging.INFO)
