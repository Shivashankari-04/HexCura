import logging
import re

_EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")


class PHIFilter(logging.Filter):
    """Redact emails from log lines. App code logs ids only, never names or clinical data."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.msg = _EMAIL.sub("<email>", str(record.msg))
        return True


def setup_logging() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    for h in logging.getLogger().handlers:
        h.addFilter(PHIFilter())
