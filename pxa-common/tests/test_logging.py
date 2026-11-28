"""로그 저장 디렉토리 설정 테스트 (config 로 위치를 바꿀 수 있어야 한다)."""
import logging
from logging.handlers import TimedRotatingFileHandler

import pytest

from pxa_common import LoggingConfig, load_raw, load_section, setup_logging


@pytest.fixture(autouse=True)
def _restore_logger():
    yield
    logging.getLogger("pxa").handlers.clear()


def test_log_directory_comes_from_config(tmp_path):
    log_dir = tmp_path / "server-logs"
    setup_logging(LoggingConfig(dir=str(log_dir), filename="app.log"))
    logging.getLogger("pxa").info("첫 로그")

    written = log_dir / "app.log"
    assert written.is_file()                       # 지정한 디렉토리에 생성
    assert "첫 로그" in written.read_text(encoding="utf-8")


def test_directory_is_created_when_missing(tmp_path):
    log_dir = tmp_path / "a" / "b" / "logs"
    setup_logging(LoggingConfig(dir=str(log_dir)))
    assert log_dir.is_dir()


def test_level_and_rotation_come_from_config(tmp_path):
    logger = setup_logging(LoggingConfig(
        dir=str(tmp_path), level="DEBUG", backup_count=7,
    ))
    assert logger.level == logging.DEBUG
    rotating = [
        h for h in logger.handlers
        if isinstance(h, TimedRotatingFileHandler)
    ]
    assert len(rotating) == 1
    assert rotating[0].backupCount == 7


def test_repeated_setup_does_not_duplicate_handlers(tmp_path):
    setup_logging(LoggingConfig(dir=str(tmp_path)))
    logger = setup_logging(LoggingConfig(dir=str(tmp_path)))
    assert len(logger.handlers) == 2               # 파일 + 콘솔


def test_directory_can_be_changed_in_config_file(tmp_path):
    config = tmp_path / "config.yaml"
    moved = tmp_path / "moved-logs"
    config.write_text(
        f'logging:\n  dir: "{moved.as_posix()}"\n  level: "WARNING"\n',
        encoding="utf-8",
    )
    cfg = load_section("logging", LoggingConfig, load_raw(str(config)))
    setup_logging(cfg)

    logging.getLogger("pxa").warning("경고")
    assert (moved / "app.log").is_file()
