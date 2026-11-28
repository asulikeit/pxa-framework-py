"""pxa-db-connector 자체 예외.

다른 pxa 패키지에 의존하지 않는다. 각 예외는 애플리케이션 코드(``code``)를
가지며, 표준 응답으로의 변환은 상위 계층(또는 통합 어댑터)이 담당한다.
"""
from __future__ import annotations

from typing import Any, Optional


class DbConnectorError(Exception):
    """pxa-db-connector 공통 예외 베이스."""

    default_code = "pxa-20006"
    default_message = "데이터베이스 처리 중 오류가 발생했습니다."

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


class DbError(DbConnectorError):
    """엔진/커넥션/트랜잭션 오류 (pxa-20006)."""


class NotFoundError(DbConnectorError):
    """없는 데이터를 조회/변경 (pxa-20004)."""

    default_code = "pxa-20004"
    default_message = "데이터를 찾을 수 없습니다."


class ValidationError(DbConnectorError):
    """정합성 검증 실패 (pxa-20001)."""

    default_code = "pxa-20001"
    default_message = "요청 데이터 검증에 실패했습니다."


class RequiredFieldError(DbConnectorError):
    """필수 데이터 누락 (pxa-20002)."""

    default_code = "pxa-20002"
    default_message = "필수 데이터가 누락되었습니다."

    def __init__(self, missing: Any = None, *, result: Any = None):
        fields = missing if isinstance(missing, str) else ", ".join(missing or [])
        message = (
            f"필수 데이터가 누락되었습니다: {fields}" if fields
            else self.default_message
        )
        super().__init__(message, result=result)
