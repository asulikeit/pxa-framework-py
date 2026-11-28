"""공통 응답 포맷 (요구사항 5, 6).

모든 API 응답은 동일한 JSON 구조로 내려간다::

    {
        "success": true,
        "code": "pxa-10000",
        "message": "정상 처리되었습니다.",
        "result": { ... }
    }

주니어 개발자는 ``ApiResponse.ok(result, message)`` 처럼
결과값과 메시지만 넣으면 된다. HTTP 상태코드는 항상 200 이며,
정상/비정상은 code(pxa-1xxxx/pxa-2xxxx)로 구분한다.

메시지를 생략하면 메시지 카탈로그(pxa.messages)에서 코드에 해당하는
메시지를 조회한다. 카탈로그에 없으면 AppCode 의 기본 메시지를 사용한다.
"""
from __future__ import annotations

from typing import Any, Generic, Optional, TypeVar

from .fastapi import BaseModel

from .codes import AppCode
from .messages.catalog import get_message

T = TypeVar("T")


class ApiResponse(BaseModel, Generic[T]):
    """표준 응답 봉투(envelope). 라우터는 이 객체를 그대로 return 한다."""

    success: bool
    code: str
    message: str
    result: Optional[T] = None

    @classmethod
    def ok(
        cls,
        result: Any = None,
        message: Optional[str] = None,
    ) -> "ApiResponse":
        """성공 응답. 개발자는 result 와 (선택적으로) message 만 채운다."""
        return cls(
            success=True,
            code=AppCode.SUCCESS.code,
            message=message or get_message(
                AppCode.SUCCESS.code, default=AppCode.SUCCESS.message
            ),
            result=result,
        )

    @classmethod
    def fail(
        cls,
        code: AppCode = AppCode.UNKNOWN_ERROR,
        message: Optional[str] = None,
        result: Any = None,
    ) -> "ApiResponse":
        """실패 응답. 코드는 AppCode Enum 에서 선택한다."""
        return cls(
            success=False,
            code=code.code,
            message=message or get_message(code.code, default=code.message),
            result=result,
        )
