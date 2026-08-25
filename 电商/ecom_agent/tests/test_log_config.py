import logging

from config.log_config import setup_logging
from config.path_config import LOGS_RUNTIME_DIR, LOGS_ERROR_DIR


def test_setup_logging_creates_runtime_file():
    logger = setup_logging("DEBUG")
    logger.info("test message")
    for h in logger.handlers:
        h.flush()
    assert (LOGS_RUNTIME_DIR / "app.log").exists()


def test_setup_logging_returns_ecom_agent_logger():
    logger = setup_logging()
    assert logger.name == "ecom_agent"


def test_setup_logging_idempotent():
    l1 = setup_logging()
    n1 = len(l1.handlers)
    l2 = setup_logging()
    n2 = len(l2.handlers)
    assert n1 == n2  # 重复调用不重复添加 handler


def test_setup_logging_respects_level():
    logger = setup_logging("WARNING")
    assert logger.level == logging.WARNING
