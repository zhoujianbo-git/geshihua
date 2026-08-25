import logging
from logging.handlers import RotatingFileHandler

from config.path_config import LOGS_RUNTIME_DIR, LOGS_ERROR_DIR, ensure_dirs
from config.settings import settings


_DEFAULT_FMT = "%(asctime)s | %(levelname)-7s | %(name)s | %(message)s"


def setup_logging(level: str | None = None) -> logging.Logger:
    """初始化全局日志：控制台 + runtime/app.log + error/error.log

    重复调用不会重复添加 handler。
    """
    ensure_dirs()
    logger = logging.getLogger("ecom_agent")
    lv = (level or settings.LOG_LEVEL).upper()
    logger.setLevel(lv)

    # 已初始化过则只更新 level，不重复添加 handler
    if getattr(logger, "_inited", False):
        return logger

    formatter = logging.Formatter(_DEFAULT_FMT)

    # 控制台
    console = logging.StreamHandler()
    console.setLevel(lv)
    console.setFormatter(formatter)
    logger.addHandler(console)

    # 运行日志（滚动 5MB * 3）
    runtime_handler = RotatingFileHandler(
        LOGS_RUNTIME_DIR / "app.log",
        maxBytes=5 * 1024 * 1024,
        backupCount=3,
        encoding="utf-8",
    )
    runtime_handler.setLevel(lv)
    runtime_handler.setFormatter(formatter)
    logger.addHandler(runtime_handler)

    # 错误日志
    error_handler = RotatingFileHandler(
        LOGS_ERROR_DIR / "error.log",
        maxBytes=5 * 1024 * 1024,
        backupCount=3,
        encoding="utf-8",
    )
    error_handler.setLevel(logging.ERROR)
    error_handler.setFormatter(formatter)
    logger.addHandler(error_handler)

    logger._inited = True
    return logger


def get_logger(name: str = "ecom_agent") -> logging.Logger:
    """获取子 logger，自动初始化根 logger

    用法：
        from config.log_config import get_logger
        logger = get_logger("main")
    """
    setup_logging()
    if name == "ecom_agent":
        return logging.getLogger("ecom_agent")
    return logging.getLogger(f"ecom_agent.{name}")
