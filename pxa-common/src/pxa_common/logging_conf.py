"""로깅 설정.

로그는 config 에 지정된 디렉토리에 파일로 저장되며 자정마다 회전한다.
디렉토리 위치/레벨/보관일수는 config 파일에서 변경한다.
"""
from __future__ import annotations

import logging
from logging.handlers import TimedRotatingFileHandler
from pathlib import Path
from typing import Optional

from .config import LoggingConfig, get_logging_config

_LOG_FORMAT = "%(asctime)s | %(levelname)-7s | %(name)s | %(message)s"


def setup_logging(cfg: Optional[LoggingConfig] = None) -> logging.Logger:
    """'pxa' 로거에 콘솔 + 파일(자정 회전) 핸들러를 구성한다."""
    cfg = cfg or get_logging_config()
    log_dir = Path(cfg.dir)
    log_dir.mkdir(parents=True, exist_ok=True)

    logger = logging.getLogger("pxa")
    logger.setLevel(cfg.level.upper())
    logger.handlers.clear()
    logger.propagate = False

    formatter = logging.Formatter(_LOG_FORMAT)

    file_handler = TimedRotatingFileHandler(
        filename=str(log_dir / cfg.filename),
        when=cfg.rotate_when,
        backupCount=cfg.backup_count,
        encoding="utf-8",
    )
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    logger.info("로깅 초기화 완료: dir=%s level=%s", cfg.dir, cfg.level)
    return logger
