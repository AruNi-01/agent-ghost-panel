"""日志模块"""

import logging
import sys
from pathlib import Path
from datetime import datetime
from typing import Optional


class Logger:
    """日志器类"""

    def __init__(
        self, name: str = "ghost", log_file: Optional[Path] = None, level: int = logging.INFO
    ):
        self.logger = logging.getLogger(name)
        self.logger.setLevel(level)

        # 清除现有处理器
        self.logger.handlers.clear()

        # 控制台处理器
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(level)
        console_format = logging.Formatter("%(asctime)s - %(name)s - %(levelname)s - %(message)s")
        console_handler.setFormatter(console_format)
        self.logger.addHandler(console_handler)

        # 文件处理器
        if log_file:
            log_file.parent.mkdir(parents=True, exist_ok=True)
            file_handler = logging.FileHandler(log_file, encoding="utf-8")
            file_handler.setLevel(level)
            file_format = logging.Formatter("%(asctime)s - %(name)s - %(levelname)s - %(message)s")
            file_handler.setFormatter(file_format)
            self.logger.addHandler(file_handler)

    def debug(self, message: str, **kwargs):
        """调试日志"""
        self.logger.debug(message)

    def info(self, message: str, **kwargs):
        """信息日志"""
        self.logger.info(message)

    def warning(self, message: str, **kwargs):
        """警告日志"""
        self.logger.warning(message)

    def error(self, message: str, **kwargs):
        """错误日志"""
        self.logger.error(message)

    def critical(self, message: str, **kwargs):
        """严重错误日志"""
        self.logger.critical(message)

    def exception(self, message: str, **kwargs):
        """异常日志"""
        self.logger.exception(message)


# 全局日志器实例
_log_instance: Optional[Logger] = None


def get_logger(
    name: str = "ghost", log_file: Optional[Path] = None, level: int = logging.INFO
) -> Logger:
    """获取日志器实例"""
    global _log_instance

    if _log_instance is None:
        _log_instance = Logger(name=name, log_file=log_file, level=level)

    return _log_instance


def log(message: str, level: str = "info"):
    """便捷日志函数"""
    logger = get_logger()
    level = level.lower()

    if level == "debug":
        logger.debug(message)
    elif level == "info":
        logger.info(message)
    elif level == "warning":
        logger.warning(message)
    elif level == "error":
        logger.error(message)
    elif level == "critical":
        logger.critical(message)
