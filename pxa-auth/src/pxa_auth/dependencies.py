"""인증 의존성 및 초기화.

- 앱 시작 시 ``init_auth(settings)`` 로 세션 저장소/응답 포맷을 구성한다.
- ``current_user`` 는 HttpOnly 쿠키의 opaque token 을 검증해 사용자 정보를 준다.
  개발자는 ``user: dict = Depends(current_user)`` 만 쓰면 인증이 적용된다.
"""
from __future__ import annotations

from typing import Any, Optional

from fastapi import Request

from .errors import UnauthorizedError
from .messages import resolve
from .responders import DictResponder, Responder
from .session_store import SessionStore
from .settings import AuthSettings
from .user_store import (
    SqlUserStore,
    UserDbSettings,
    UserStore,
    make_authenticator,
)

_settings: Optional[AuthSettings] = None
_store: Optional[SessionStore] = None
_responder: Responder = DictResponder()
_user_store: Optional[UserStore] = None
_user_db: Optional[UserDbSettings] = None


def init_auth(
    settings: Optional[AuthSettings] = None,
    *,
    store: Optional[SessionStore] = None,
    redis_client: Any = None,
    responder: Optional[Responder] = None,
    user_db: Optional[UserDbSettings] = None,
    user_store: Optional[UserStore] = None,
) -> SessionStore:
    """앱 시작 시 1회 호출. 설정·세션 저장소·사용자 DB·응답 포맷을 등록한다.

    Args:
        settings: 개발자가 채운 AuthSettings (미지정 시 기본값).
        store: 세션 저장소 직접 주입(테스트 등).
        redis_client: Redis 클라이언트 주입(fakeredis 등).
        responder: 응답 포맷 주입. 미지정 시 최소 dict 응답.
        user_db: 사용자 DB 설정. 주면 DB 사용자 저장소를 구성한다.
        user_store: 사용자 저장소 직접 주입(LDAP/SSO 등 대체 구현).
    """
    global _settings, _store, _responder, _user_store, _user_db
    _settings = settings or AuthSettings()
    _store = store or SessionStore(_settings, client=redis_client)
    if responder is not None:
        _responder = responder
    _user_db = user_db or UserDbSettings()
    if user_store is not None:
        _user_store = user_store
    elif user_db is not None:
        _user_store = SqlUserStore(user_db)
    return _store


def shutdown_auth() -> None:
    """앱 종료 시 자원 정리."""
    global _settings, _store, _responder, _user_store, _user_db
    if _store is not None:
        _store.close()
    closer = getattr(_user_store, "close", None)
    if closer is not None:
        closer()
    _settings = None
    _store = None
    _responder = DictResponder()
    _user_store = None
    _user_db = None


def get_user_store() -> UserStore:
    """등록된 사용자 저장소. 없으면 설정 누락을 알린다."""
    if _user_store is None:
        raise RuntimeError(
            "사용자 저장소가 없습니다. init_auth(user_db=UserDbSettings(...)) "
            "로 DB 를 지정하거나 authenticator 를 직접 넘기세요."
        )
    return _user_store


def get_authenticator():
    """사용자 저장소를 사용하는 인증 콜백을 만든다."""
    return make_authenticator(get_user_store(), _user_db or UserDbSettings())


def set_responder(responder: Responder) -> None:
    """응답 포맷을 교체한다(어댑터에서 사용)."""
    global _responder
    _responder = responder


def get_responder() -> Responder:
    return _responder


def get_settings() -> AuthSettings:
    """현재 적용된 설정. init_auth 전이면 기본값을 돌려준다."""
    return _settings or AuthSettings()


def get_session_store() -> SessionStore:
    if _store is None:
        raise RuntimeError(
            "세션 저장소가 초기화되지 않았습니다. init_auth() 를 먼저 호출하세요."
        )
    return _store


def message(key: str) -> str:
    """설정에서 재정의 가능한 메시지."""
    return resolve(get_settings().messages, key)


def _read_token(request: Request) -> Optional[str]:
    return request.cookies.get(get_settings().cookie_name)


def current_user(request: Request) -> dict[str, Any]:
    """필수 인증 의존성. 미인증이면 UnauthorizedError(pxa-20003)."""
    token = _read_token(request)
    if not token:
        raise UnauthorizedError(message("login_required"))
    session = get_session_store().get(token)
    if session is None:
        raise UnauthorizedError(message("session_expired"))
    return session


def optional_user(request: Request) -> Optional[dict[str, Any]]:
    """선택 인증 의존성. 미인증이면 None 을 반환한다."""
    token = _read_token(request)
    if not token:
        return None
    return get_session_store().get(token)
