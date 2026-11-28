"""pxa-framework — FastAPI 기반 주니어 개발자용 공통 프레임워크.

주니어 개발자가 import 하는 단일 진입점이다. 도메인 로직만 작성하면
로깅/예외/인증/DB/응답/메시지/에이전트연계/배치 등 공통기능은
프레임워크가 제공한다.
"""
from .app import create_app
from .codes import AppCode
from .config import Settings, get_settings, load_settings
from .db import (
    Base,
    Repository,
    SqlRepository,
    session_scope,
)
from .exceptions import (
    AgentError,
    AgentTimeoutError,
    AppError,
    DbError,
    NotFoundError,
    RequiredFieldError,
    UnauthorizedError,
    ValidationError,
)
from .messages import msg, register_messages
from .response import ApiResponse

__version__ = "0.2.0"

__all__ = [
    "create_app",
    "ApiResponse",
    "AppCode",
    "Settings",
    "get_settings",
    "load_settings",
    "Base",
    "Repository",
    "SqlRepository",
    "session_scope",
    "AppError",
    "NotFoundError",
    "ValidationError",
    "RequiredFieldError",
    "UnauthorizedError",
    "DbError",
    "AgentError",
    "AgentTimeoutError",
    "msg",
    "register_messages",
]
