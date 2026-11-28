"""메시지 카탈로그 (메시지처리 공통 모듈).

- 모든 사용자 노출 메시지는 이 카탈로그에서 key(코드) 로 관리한다.
- 프레임워크 기본 메시지는 ``default.yaml`` 에 동봉된다.
- 애플리케이션은 자체 메시지 YAML 을 config(messages.files)에 등록하거나
  ``register_messages()`` 로 코드에서 직접 추가/재정의할 수 있다.
- ``{name}`` 형태의 포맷 파라미터를 지원한다.

주니어 개발자 사용 예::

    from pxa.messages import msg
    msg("item.created", name="사과")   # -> "항목 '사과' 이(가) 생성되었습니다."
"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Iterable, Mapping, Optional

import yaml

logger = logging.getLogger("pxa")

_DEFAULT_FILE = Path(__file__).parent / "default.yaml"

_catalog: dict[str, str] = {}


def _flatten(data: Mapping, prefix: str = "") -> dict[str, str]:
    """중첩 dict 를 'a.b.c' 형태의 평탄한 key 로 변환한다."""
    flat: dict[str, str] = {}
    for key, value in data.items():
        full = f"{prefix}{key}"
        if isinstance(value, Mapping):
            flat.update(_flatten(value, f"{full}."))
        else:
            flat[full] = str(value)
    return flat


def register_messages(mapping: Mapping[str, object]) -> None:
    """메시지를 추가/재정의한다. 중첩 dict 는 'a.b' key 로 평탄화된다."""
    _catalog.update(_flatten(mapping))


def load_message_files(paths: Iterable[str]) -> None:
    """YAML 메시지 파일들을 로드한다 (config: messages.files)."""
    for p in paths:
        path = Path(p)
        if not path.is_file():
            logger.warning("메시지 파일을 찾을 수 없습니다: %s", p)
            continue
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        register_messages(data)
        logger.info("메시지 파일 로드: %s (%d건)", p, len(data))


def get_message(
    key: str,
    default: Optional[str] = None,
    **params: object,
) -> str:
    """key 로 메시지를 조회한다.

    카탈로그에 없으면 default, default 도 없으면 key 자체를 반환한다.
    포맷 파라미터가 부족해도 예외 없이 원문 템플릿을 반환한다.
    """
    template = _catalog.get(key, default if default is not None else key)
    if params:
        try:
            return template.format(**params)
        except (KeyError, IndexError):
            logger.warning("메시지 포맷 파라미터 불일치: key=%s", key)
    return template


# 짧은 별칭 — 주니어 개발자용
msg = get_message


def _load_defaults() -> None:
    if _DEFAULT_FILE.is_file():
        data = yaml.safe_load(_DEFAULT_FILE.read_text(encoding="utf-8")) or {}
        register_messages(data)


_load_defaults()
