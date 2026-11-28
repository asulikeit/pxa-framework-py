"""FastAPI 파사드 모듈 (요구사항: FastAPI 직접 노출 금지).

주니어 개발자는 ``fastapi`` / ``pydantic`` 을 직접 import 하지 않고
오직 ``pxa.fastapi`` 만 사용한다. 프레임워크가 어떤 웹 프레임워크/버전을
쓰는지는 캡슐화되어, 추후 교체/업그레이드 시 사용자 코드를 바꿀 필요가 없다.

사용 예::

    from pxa.fastapi import APIRouter, Depends, BaseModel

내부 구현은 FastAPI 0.128 을 사용하지만, 사용자는 이를 알 필요가 없다.
"""
from __future__ import annotations

# 주의: 절대 import 이므로 site-packages 의 실제 fastapi 를 가리킨다
# (이 모듈 pxa.fastapi 자기 자신을 가리키지 않는다).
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
from fastapi.testclient import TestClient
from pydantic import BaseModel, Field, field_validator, model_validator

__all__ = [
    # 라우팅/의존성
    "APIRouter",
    "Depends",
    "FastAPI",
    "Request",
    "Response",
    "BackgroundTasks",
    "WebSocket",
    "HTTPException",
    "RequestValidationError",
    "status",
    # 파라미터 선언
    "Body",
    "Cookie",
    "File",
    "Form",
    "Header",
    "Path",
    "Query",
    "UploadFile",
    # 응답 타입
    "JSONResponse",
    "HTMLResponse",
    "PlainTextResponse",
    "RedirectResponse",
    "StreamingResponse",
    "FileResponse",
    # 스키마(pydantic)
    "BaseModel",
    "Field",
    "field_validator",
    "model_validator",
    # 테스트
    "TestClient",
]
