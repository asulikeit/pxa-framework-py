"""설정 파일 관리 테스트."""
import os

import pytest

from pxa_common import load_raw, load_section
from pxa_common.config import AppConfig, LoggingConfig

_YAML = """
app:
  name: "my-service"
  debug: true
logging:
  dir: "/var/log/pxa"
  level: "DEBUG"
db:
  host: "db.internal"
  port: 6543
"""


def _write(tmp_path):
    path = tmp_path / "config.yaml"
    path.write_text(_YAML, encoding="utf-8")
    return str(path)


def test_load_section_typed(tmp_path):
    raw = load_raw(_write(tmp_path))
    app = load_section("app", AppConfig, raw)
    assert app.name == "my-service"
    assert app.debug is True


def test_missing_section_uses_defaults(tmp_path):
    raw = load_raw(_write(tmp_path))
    # config 에 없는 섹션은 모델 기본값으로 생성된다
    raw.pop("logging")
    log = load_section("logging", LoggingConfig, raw)
    assert log.dir == "./logs"
    assert log.level == "INFO"


def test_env_override_wins(tmp_path):
    os.environ["PXA_APP__NAME"] = "from-env"
    try:
        raw = load_raw(_write(tmp_path))
        assert load_section("app", AppConfig, raw).name == "from-env"
    finally:
        del os.environ["PXA_APP__NAME"]


def test_unknown_section_is_generic(tmp_path):
    # 공통 모듈은 db 섹션의 구조를 몰라도 원본을 그대로 전달한다(느슨한 결합)
    raw = load_raw(_write(tmp_path))
    assert raw["db"]["host"] == "db.internal"


def test_env_override_replaces_scalar_section(tmp_path):
    # config 에 스칼라가 있는 자리에 중첩 환경변수가 와도 깨지지 않아야 한다
    path = tmp_path / "config.yaml"
    path.write_text("app: not-a-mapping\n", encoding="utf-8")
    os.environ["PXA_APP__NAME"] = "from-env"
    try:
        raw = load_raw(str(path))
        assert raw["app"] == {"name": "from-env"}
    finally:
        del os.environ["PXA_APP__NAME"]


def test_scalar_section_reports_clear_error(tmp_path):
    path = tmp_path / "config.yaml"
    path.write_text("app: not-a-mapping\n", encoding="utf-8")
    raw = load_raw(str(path))
    with pytest.raises(ValueError, match="app"):
        load_section("app", AppConfig, raw)


def test_missing_config_file_falls_back_to_defaults(tmp_path):
    raw = load_raw(str(tmp_path / "does-not-exist.yaml"))
    assert raw == {}
    assert load_section("app", AppConfig, raw).name == "pxa-app"
