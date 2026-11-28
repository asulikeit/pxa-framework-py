"""공통 예외 및 예외 핸들러.

프레임워크 전역 예외를 하나의 ``AppError`` 계열로 관리하고,
표준 응답 포맷(ApiResponse)으로 자동 변환한다.
주니어 개발자는 ``raise NotFoundError("...")`` 처럼 의미만 표현하면 된다.
"""
from __future__ import annotations

import logging
from typing import Any, Optional

from .codes import AppCode
from .fastapi import (
    FastAPI,
    JSONResponse,
    Request,
    RequestValidationError,
)
from .response import ApiResponse

logger = logging.getLogger("pxa")


class AppError(Exception):
    """공통 예외 베이스. 항상 AppCode 를 가진다."""

    def __init__(
        self,
        code: AppCode = AppCode.UNKNOWN_ERROR,
        message: Optional[str] = None,
        result: Any = None,
    ):
        self.code = code
        self.message = message or code.message
        self.result = result
        super().__init__(self.message)


class NotFoundError(AppError):
    """없는 데이터를 조회/변경할 때 (pxa-20004)."""

    def __init__(self, message: Optional[str] = None, result: Any = None):
        super().__init__(AppCode.NOT_FOUND, message, result)


class ValidationError(AppError):
    """데이터 정합성 검증 실패 (pxa-20001)."""

    def __init__(self, message: Optional[str] = None, result: Any = None):
        super().__init__(AppCode.VALIDATION_ERROR, message, result)


class RequiredFieldError(AppError):
    """필수 데이터 누락 (pxa-20002)."""

    def __init__(self, missing: list[str] | str, result: Any = None):
        fields = missing if isinstance(missing, str) else ", ".join(missing)
        message = f"필수 데이터가 누락되었습니다: {fields}"
        super().__init__(AppCode.REQUIRED_FIELD_MISSING, message, result)


class UnauthorizedError(AppError):
    """인증 실패 (pxa-20003)."""

    def __init__(self, message: Optional[str] = None):
        super().__init__(AppCode.UNAUTHORIZED, message)


class ForbiddenError(AppError):
    """권한 없음 (pxa-20005)."""

    def __init__(self, message: Optional[str] = None):
        super().__init__(AppCode.FORBIDDEN, message)


class DbError(AppError):
    """DB 처리 오류 (pxa-20006)."""

    def __init__(self, message: Optional[str] = None):
        super().__init__(AppCode.DB_ERROR, message)


class DuplicatedError(AppError):
    """중복 데이터 (pxa-20007)."""

    def __init__(self, message: Optional[str] = None):
        super().__init__(AppCode.DUPLICATED, message)


def _json(payload: ApiResponse) -> JSONResponse:
    # 모든 응답의 HTTP status 는 200 으로 고정한다.
    return JSONResponse(status_code=200, content=payload.model_dump())


def register_exception_handlers(app: FastAPI) -> None:
    """FastAPI 앱에 공통 예외 핸들러를 등록한다."""

    @app.exception_handler(AppError)
    async def _handle_app_error(request: Request, exc: AppError) -> JSONResponse:
        logger.warning(
            "AppError code=%s path=%s msg=%s",
            exc.code.code, request.url.path, exc.message,
        )
        return _json(ApiResponse.fail(exc.code, exc.message, exc.result))

    @app.exception_handler(RequestValidationError)
    async def _handle_request_validation(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        details = [
            {"field": ".".join(str(p) for p in e["loc"]), "msg": e["msg"]}
            for e in exc.errors()
        ]
        logger.info("RequestValidationError path=%s", request.url.path)
        return _json(ApiResponse.fail(AppCode.VALIDATION_ERROR, result=details))

    @app.exception_handler(Exception)
    async def _handle_unexpected(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled error path=%s", request.url.path)
        return _json(ApiResponse.fail(AppCode.UNKNOWN_ERROR))
