"""인증 의존성 (요구사항 1, 4, 13).

- SessionStore 싱글톤을 관리한다(앱 시작 시 init_session_store 로 주입).
- current_user 는 HttpOnly 쿠키의 opaque token 을 검증해 사용자 정보를 돌려준다.
  주니어 개발자는 ``user = Depends(current_user)`` 만 쓰면 인증이 적용된다.
"""
from __future__ import annotations

from typing import Any, Optional

from ..fastapi import Request

from ..config import AuthConfig, get_settings
from ..exceptions import UnauthorizedError
from .session_store import SessionStore

_store: Optional[SessionStore] = None
_auth_cfg: Optional[AuthConfig] = None


def init_session_store(store: SessionStore, auth_cfg: AuthConfig) -> None:
    """create_app 시점에 세션 저장소와 인증설정을 등록한다."""
    global _store, _auth_cfg
    _store = store
    _auth_cfg = auth_cfg


def get_session_store() -> SessionStore:
    if _store is None:
        raise RuntimeError("SessionStore 가 초기화되지 않았습니다.")
    return _store


def get_auth_config() -> AuthConfig:
    return _auth_cfg or get_settings().auth


def _read_token(request: Request) -> Optional[str]:
    cfg = get_auth_config()
    return request.cookies.get(cfg.cookie_name)


def current_user(request: Request) -> dict[str, Any]:
    """필수 인증 의존성. 미인증이면 UnauthorizedError(pxa-20003)."""
    token = _read_token(request)
    if not token:
        raise UnauthorizedError("로그인이 필요합니다.")
    session = get_session_store().get(token)
    if session is None:
        raise UnauthorizedError("세션이 만료되었거나 유효하지 않습니다.")
    return session


def optional_user(request: Request) -> Optional[dict[str, Any]]:
    """선택 인증 의존성. 미인증이면 None 을 반환한다."""
    token = _read_token(request)
    if not token:
        return None
    return get_session_store().get(token)
