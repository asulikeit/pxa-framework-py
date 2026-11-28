"""pxa-common 통합 어댑터 (선택).

DB 예외를 pxa-common 표준 응답(ApiResponse)으로 변환한다.

    from pxa_db_connector.integrations.pxa_common import use_pxa_common
    use_pxa_common(app)      # 명시적으로 한 줄

설치: ``pip install "pxa-db-connector[common]"``
"""
from __future__ import annotations

from typing import Any

try:
    from pxa_common import ApiResponse, AppCode
except ImportError as exc:  # pragma: no cover
    raise ImportError(
        "이 어댑터는 pxa-common 이 필요합니다: "
        'pip install "pxa-db-connector[common]"'
    ) from exc

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse

from ..errors import DbConnectorError


def to_api_response(exc: DbConnectorError) -> Any:
    """DB 예외를 pxa-common 표준 실패 응답으로 변환한다."""
    try:
        app_code = AppCode(exc.code)      # "pxa-20004" -> AppCode.NOT_FOUND
    except ValueError:
        app_code = AppCode.DB_ERROR
    return ApiResponse.fail(app_code, exc.message, exc.result)


def use_pxa_common(app: FastAPI) -> None:
    """DbConnectorError -> 표준 에러응답 핸들러를 등록한다."""

    @app.exception_handler(DbConnectorError)
    async def _handle_db_error(request: Request, exc: DbConnectorError):
        return JSONResponse(
            status_code=200, content=jsonable_encoder(to_api_response(exc))
        )
