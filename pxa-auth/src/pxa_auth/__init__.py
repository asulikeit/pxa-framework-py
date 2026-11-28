"""pxa-auth — 인증 처리 (Opaque Token + Redis + HttpOnly 쿠키).

**단독 사용 가능**: 다른 pxa 패키지에 의존하지 않는다(fastapi, redis 만 사용).
설정 관리는 개발자의 몫이며, 이 패키지는 ``AuthSettings`` 만 받아서 동작한다.
응답 포맷은 ``Responder`` 주입으로 결정한다.

사용자 정보는 DB(기본 PostgreSQL)에 저장하며, ``UserDbSettings.dialect`` 만
바꾸면 MariaDB 등으로 교체된다. Redis 사용은 ``SessionStore`` 안에 숨어 있어
개발자가 알 필요가 없다.

pxa-common 과 함께 쓰려면 ``pxa_auth.integrations.pxa_common.use_pxa_common()``
을 명시적으로 호출한다.
"""
from .dependencies import (
    current_user,
    get_authenticator,
    get_responder,
    get_session_store,
    get_settings,
    get_user_store,
    init_auth,
    message,
    optional_user,
    set_responder,
    shutdown_auth,
)
from .errors import AuthError, UnauthorizedError
from .handlers import register_auth_error_handler
from .messages import DEFAULT_MESSAGES
from .responders import DictResponder, Responder
from .router import (
    Authenticator,
    build_auth_router,
    clear_session_cookie,
    set_session_cookie,
)
from .security import hash_password, verify_password
from .session_store import SessionStore
from .settings import AuthSettings
from .user_store import (
    InMemoryUserStore,
    SqlUserStore,
    UserDbSettings,
    UserStore,
    make_authenticator,
)

__version__ = "0.1.0"

__all__ = [
    "AuthSettings",
    "SessionStore",
    "init_auth",
    "shutdown_auth",
    "get_session_store",
    "get_settings",
    # 사용자 저장소 (DB 추상화)
    "UserDbSettings",
    "UserStore",
    "SqlUserStore",
    "InMemoryUserStore",
    "make_authenticator",
    "get_user_store",
    "get_authenticator",
    "message",
    "DEFAULT_MESSAGES",
    "current_user",
    "optional_user",
    "build_auth_router",
    "Authenticator",
    "set_session_cookie",
    "clear_session_cookie",
    "register_auth_error_handler",
    "AuthError",
    "UnauthorizedError",
    "Responder",
    "DictResponder",
    "set_responder",
    "get_responder",
    "hash_password",
    "verify_password",
]
