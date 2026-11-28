"""pxa-auth 자체 예외.

다른 pxa 패키지에 의존하지 않는다. 각 예외는 애플리케이션 코드(``code``)를
가지며, 응답 변환은 Responder 가 담당한다.
"""
from __future__ import annotations

from typing import Any, Optional


class AuthError(Exception):
    """pxa-auth 공통 예외 베이스."""

    default_code = "pxa-20000"
    default_message = "인증 처리 중 오류가 발생했습니다."

    def __init__(
        self,
        message: Optional[str] = None,
        *,
        code: Optional[str] = None,
        result: Any = None,
    ):
        self.code = code or self.default_code
        self.message = message or self.default_message
        self.result = result
        super().__init__(self.message)


class UnauthorizedError(AuthError):
    """인증 실패/미인증 (pxa-20003)."""

    default_code = "pxa-20003"
    default_message = "인증이 필요합니다."
