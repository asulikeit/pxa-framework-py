"""인증 라우터 (login / logout / me).

- 로그인 성공 시 opaque token 을 Redis 에 저장하고 HttpOnly 쿠키를
  Set-Cookie 응답헤더로 내려준다(프론트엔드가 전달받음).
- 실제 사용자 검증은 ``authenticator`` 콜백으로 주입한다.
- 응답 포맷은 주입된 Responder 가 결정한다(기본: 최소 dict).
"""
from __future__ import annotations

from typing import Any, Callable, Optional

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel

from .dependencies import (
    current_user,
    get_authenticator,
    get_responder,
    get_session_store,
    get_settings,
    message,
)
from .errors import UnauthorizedError

# (username, password) -> 세션에 저장할 사용자 dict | None
Authenticator = Callable[[str, str], Optional[dict[str, Any]]]


class LoginRequest(BaseModel):
    username: str
    password: str


def set_session_cookie(response: Response, token: str) -> None:
    """HttpOnly 세션 쿠키를 Set-Cookie 헤더로 내려준다."""
    cfg = get_settings()
    response.set_cookie(
        key=cfg.cookie_name,
        value=token,
        max_age=cfg.session_ttl_seconds,
        httponly=True,                    # JS 접근 차단
        secure=cfg.cookie_secure,
        samesite=cfg.cookie_samesite,
        domain=cfg.cookie_domain,
        path=cfg.cookie_path,
    )


def clear_session_cookie(response: Response) -> None:
    """세션 쿠키를 만료시킨다.

    브라우저는 name/path/domain 이 모두 일치해야 쿠키를 지우므로
    설정값을 그대로 넘겨야 한다.
    """
    cfg = get_settings()
    response.delete_cookie(
        key=cfg.cookie_name,
        path=cfg.cookie_path,
        domain=cfg.cookie_domain,
        httponly=True,
        secure=cfg.cookie_secure,
        samesite=cfg.cookie_samesite,
    )


def build_auth_router(
    authenticator: Optional[Authenticator] = None,
    *,
    prefix: str = "/auth",
) -> APIRouter:
    """인증 라우터를 생성한다.

    ``authenticator`` 를 주지 않으면 ``init_auth(user_db=...)`` 로 등록한
    DB 사용자 저장소로 인증한다.
    """
    router = APIRouter(prefix=prefix, tags=["auth"])

    def _verify(username: str, password: str) -> Optional[dict[str, Any]]:
        return (authenticator or get_authenticator())(username, password)

    @router.post("/login")
    def login(body: LoginRequest, request: Request, response: Response):
        user = _verify(body.username, body.password)
        if user is None:
            raise UnauthorizedError(message("login_failed"))
        store = get_session_store()
        # 세션 고정(session fixation) 방지 — 기존 세션은 폐기하고 새로 발급한다.
        previous = request.cookies.get(get_settings().cookie_name)
        if previous:
            store.delete(previous)
        set_session_cookie(response, store.create(user))
        # 토큰 자체는 본문에 노출하지 않는다(쿠키로만 전달).
        return get_responder().ok(result=user, message=message("login_ok"))

    @router.post("/logout")
    def logout(request: Request, response: Response):
        token = request.cookies.get(get_settings().cookie_name)
        if token:
            get_session_store().delete(token)      # Redis 세션 폐기
        clear_session_cookie(response)
        return get_responder().ok(message=message("logout_ok"))

    @router.get("/me")
    def me(user: dict = Depends(current_user)):
        return get_responder().ok(result=user)

    return router
