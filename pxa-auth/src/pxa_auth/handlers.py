"""예외 핸들러 (단독 사용 시).

pxa-auth 예외를 주입된 Responder 포맷으로 변환한다.
자체 예외 체계를 쓰는 경우에는 이 핸들러를 등록하지 않고
``AuthError`` 를 직접 처리해도 된다.
"""
from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse

from .dependencies import get_responder
from .errors import AuthError


def register_auth_error_handler(
    app: FastAPI, *, status_code: int = 200
) -> None:
    """AuthError -> Responder 포맷 응답으로 변환하는 핸들러를 등록한다.

    status_code 기본값 200 은 "HTTP 는 항상 200, 코드로 구분" 규약을 따른다.
    """

    @app.exception_handler(AuthError)
    async def _handle_auth_error(request: Request, exc: AuthError):
        payload = get_responder().fail(exc.code, exc.message, exc.result)
        return JSONResponse(
            status_code=status_code, content=jsonable_encoder(payload)
        )
