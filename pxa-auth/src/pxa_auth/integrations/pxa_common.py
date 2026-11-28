"""pxa-common 통합 어댑터 (선택).

pxa-common 을 함께 쓰는 경우, 인증 응답을 표준 envelope(ApiResponse)로
내보내고 인증 예외를 표준 에러코드로 변환한다.

    from pxa_auth import init_auth
    from pxa_auth.integrations.pxa_common import use_pxa_common

    init_auth(settings)
    use_pxa_common(app)      # 명시적으로 한 줄

설치: ``pip install "pxa-auth[common]"``
"""
from __future__ import annotations

from typing import Any, Optional

try:
    from pxa_common import ApiResponse, AppCode
except ImportError as exc:  # pragma: no cover
    raise ImportError(
        "이 어댑터는 pxa-common 이 필요합니다: "
        'pip install "pxa-auth[common]"'
    ) from exc

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse

from ..dependencies import set_responder
from ..errors import AuthError


class CommonResponder:
    """pxa-common 의 표준 응답 포맷(ApiResponse)으로 응답한다."""

    def ok(self, result: Any = None, message: Optional[str] = None):
        return ApiResponse.ok(result=result, message=message)

    def fail(self, code: str, message: str, result: Any = None):
        try:
            app_code = AppCode(code)          # "pxa-20003" -> AppCode.UNAUTHORIZED
        except ValueError:
            app_code = AppCode.UNKNOWN_ERROR
        return ApiResponse.fail(app_code, message, result)


def use_pxa_common(
    app: Optional[FastAPI] = None,
    *,
    register_handler: bool = True,
) -> CommonResponder:
    """인증 응답을 pxa-common 표준 포맷으로 전환한다.

    Args:
        app: 주면 AuthError -> 표준 에러응답 핸들러를 등록한다.
        register_handler: 핸들러 등록 여부.
    """
    responder = CommonResponder()
    set_responder(responder)

    if app is not None and register_handler:
        @app.exception_handler(AuthError)
        async def _handle_auth_error(request: Request, exc: AuthError):
            payload = responder.fail(exc.code, exc.message, exc.result)
            return JSONResponse(
                status_code=200, content=jsonable_encoder(payload)
            )

    return responder
