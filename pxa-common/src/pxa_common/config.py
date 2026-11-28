"""설정 파일 관리 (코드와 환경값 분리).

- YAML config 파일 + 환경변수에서 설정을 읽는다.
- 우선순위: 환경변수(PXA_*) > config.yaml > 기본값
- config 파일 경로는 환경변수 ``PXA_CONFIG`` 로 지정한다.

각 패키지(db-connector, auth)는 자신의 설정 모델을 정의하고
``load_section("db", DbConfig)`` 처럼 자기 섹션만 읽어간다.
따라서 공통 모듈이 DB/인증 설정을 알 필요가 없다(느슨한 결합).
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Optional, Type, TypeVar

import yaml

from .fastapi import BaseModel, Field

DEFAULT_CONFIG_PATH = "config/config.yaml"

M = TypeVar("M", bound=BaseModel)

_raw_cache: Optional[dict] = None


class AppConfig(BaseModel):
    name: str = "pxa-app"
    debug: bool = False


class LoggingConfig(BaseModel):
    dir: str = "./logs"
    level: str = "INFO"
    filename: str = "app.log"
    rotate_when: str = "midnight"
    backup_count: int = 14


class MessagesConfig(BaseModel):
    files: list[str] = Field(default_factory=list)


def _apply_env_overrides(data: dict) -> dict:
    """PXA_SECTION__KEY 형태의 환경변수로 설정을 덮어쓴다.

    예) PXA_DB__HOST=db.internal  ->  data['db']['host'] = 'db.internal'
    """
    prefix = "PXA_"
    for env_key, env_val in os.environ.items():
        if not env_key.startswith(prefix) or env_key == "PXA_CONFIG":
            continue
        path = env_key[len(prefix):].lower().split("__")
        cursor = data
        for part in path[:-1]:
            # 같은 자리에 스칼라가 있으면 dict 로 바꾼다(설정 병합 중 타입 충돌 방지)
            if not isinstance(cursor.get(part), dict):
                cursor[part] = {}
            cursor = cursor[part]
        cursor[path[-1]] = env_val
    return data


def load_raw(config_path: Optional[str] = None) -> dict:
    """config 파일 + 환경변수를 병합한 원본 dict 를 만든다."""
    path = config_path or os.environ.get("PXA_CONFIG", DEFAULT_CONFIG_PATH)
    raw: dict = {}
    cfg_file = Path(path)
    if cfg_file.is_file():
        raw = yaml.safe_load(cfg_file.read_text(encoding="utf-8")) or {}
    return _apply_env_overrides(raw)


def get_raw() -> dict:
    """프로세스 전역에서 한 번만 읽는 설정 원본(캐시)."""
    global _raw_cache
    if _raw_cache is None:
        _raw_cache = load_raw()
    return _raw_cache


def reload_config(config_path: Optional[str] = None) -> dict:
    """설정을 다시 읽는다(테스트/설정 변경 시)."""
    global _raw_cache
    _raw_cache = load_raw(config_path)
    return _raw_cache


def load_section(name: str, model: Type[M], raw: Optional[dict] = None) -> M:
    """설정의 한 섹션을 타입이 보장된 모델로 만든다.

    섹션이 없으면 모델 기본값으로 생성된다.
    """
    data = (raw if raw is not None else get_raw()).get(name) or {}
    if not isinstance(data, dict):
        raise ValueError(
            f"설정의 '{name}' 섹션은 key: value 형태여야 합니다 "
            f"(현재 {type(data).__name__})."
        )
    return model(**data)


def get_app_config() -> AppConfig:
    return load_section("app", AppConfig)


def get_logging_config() -> LoggingConfig:
    return load_section("logging", LoggingConfig)


def get_messages_config() -> MessagesConfig:
    return load_section("messages", MessagesConfig)
