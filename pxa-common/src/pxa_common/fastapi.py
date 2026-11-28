"""FastAPI 파사드 (FastAPI/pydantic 직접 노출 금지).

주니어 개발자는 ``fastapi`` / ``pydantic`` 을 직접 import 하지 않고
``pxa_common.fastapi`` 만 사용한다. 내부 구현(FastAPI 0.133)이 바뀌어도
사용자 코드는 그대로 둘 수 있다.

    from pxa_common.fastapi import APIRouter, Depends, BaseModel
"""
from __future__ import annotations

from typing import TYPE_CHECKING

# 절대 import 이므로 site-packages 의 실제 fastapi 를 가리킨다.
from fastapi import (
    APIRouter,
    BackgroundTasks,
    Body,
    Cookie,
    Depends,
    FastAPI,
    File,
    Form,
    Header,
    HTTPException,
    Path,
    Query,
    Request,
    Response,
    UploadFile,
    WebSocket,
    status,
)
from fastapi.exceptions import RequestValidationError
from fastapi.responses import (
    FileResponse,
    HTMLResponse,
    JSONResponse,
    PlainTextResponse,
    RedirectResponse,
    StreamingResponse,
)
from pydantic import BaseModel, Field, field_validator, model_validator

if TYPE_CHECKING:      # 런타임에는 import 하지 않는다 (아래 __getattr__ 참고)
    from fastapi.testclient import TestClient

__all__ = [
    "APIRouter", "Depends", "FastAPI", "Request", "Response",
    "BackgroundTasks", "WebSocket", "HTTPException",
    "RequestValidationError", "status",
    "Body", "Cookie", "File", "Form", "Header", "Path", "Query", "UploadFile",
    "JSONResponse", "HTMLResponse", "PlainTextResponse", "RedirectResponse",
    "StreamingResponse", "FileResponse",
    "BaseModel", "Field", "field_validator", "model_validator",
    "TestClient",
]


def __getattr__(name: str):
    """TestClient 는 테스트에서만 쓰고 httpx 를 요구하므로 지연 import 한다.

    이렇게 해야 ``import pxa_common`` 이 운영 환경에서 httpx 없이도 된다.
    """
    if name == "TestClient":
        from fastapi.testclient import TestClient
        return TestClient
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
