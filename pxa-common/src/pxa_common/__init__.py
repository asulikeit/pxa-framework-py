"""pxa-common — PXA 공통 기반 패키지.

로깅 / 예외·에러코드 / 설정파일 관리 / 표준 request·response 포맷 /
메시지 카탈로그를 제공한다. PEP 네이밍 점검은 pxa-extend 에 있다.

다른 pxa 패키지(pxa-db-connector, pxa-auth)와는 서로 의존하지 않는다.
함께 쓰려면 각 패키지의 ``integrations.pxa_common`` 어댑터를 호출한다.
"""
from .codes import AppCode
from .config import (
    AppConfig,
    LoggingConfig,
    MessagesConfig,
    get_app_config,
    get_logging_config,
    get_messages_config,
    get_raw,
    load_raw,
    load_section,
    reload_config,
)
from .exceptions import (
    AppError,
    DbError,
    DuplicatedError,
    ForbiddenError,
    NotFoundError,
    RequiredFieldError,
    UnauthorizedError,
    ValidationError,
    register_exception_handlers,
)
from .logging_conf import setup_logging
from .messages import load_message_files, msg, register_messages
from .middleware import RequestLoggingMiddleware
from .response import ApiResponse

__version__ = "0.133.0"

__all__ = [
    "ApiResponse",
    "AppCode",
    "AppConfig",
    "LoggingConfig",
    "MessagesConfig",
    "load_raw",
    "get_raw",
    "reload_config",
    "load_section",
    "get_app_config",
    "get_logging_config",
    "get_messages_config",
    "setup_logging",
    "RequestLoggingMiddleware",
    "register_exception_handlers",
    "AppError",
    "NotFoundError",
    "ValidationError",
    "RequiredFieldError",
    "UnauthorizedError",
    "ForbiddenError",
    "DbError",
    "DuplicatedError",
    "msg",
    "register_messages",
    "load_message_files",
]
