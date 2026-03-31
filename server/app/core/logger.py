import logging

from .config import APP_NAME

logger = logging.getLogger(APP_NAME)
if not logger.handlers:
    handler = logging.StreamHandler()
    handler.setFormatter(
        logging.Formatter("%(asctime)s %(levelname)s %(message)s"),
    )
    logger.addHandler(handler)
logger.setLevel(logging.INFO)
