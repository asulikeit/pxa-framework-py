"""인증 라우터 (요구사항 1, 4).

login/logout/me 엔드포인트를 기본 제공한다.
- 로그인 성공 시 opaque token 을 Redis 에 저장하고, HttpOnly 쿠키를
  Set-Cookie 응답헤더로 내려준다(프론트엔드가 전달받음).
- 실제 사용자 검증 로직은 ``authenticator`` 콜백으로 주입한다
  (DB 조회 등 도메인 로직은 주니어 개발자가 짧게 구현).
"""
from __future__ import annotations

from typing import Any, Callable, Optional

from ..fastapi import APIRouter, BaseModel, Depends, Request, Response
from ..exceptions import UnauthorizedError
from ..response import ApiResponse
from .dependencies import current_user, get_auth_config, get_session_store

# (username, password) -> 세션에 저장할 사용자 dict | None
Authenticator = Callable[[str, str], Optional[dict[str, Any]]]


class LoginRequest(BaseModel):
    username: str
    password: str


def _set_session_cookie(response: Response, token: str) -> None:
    cfg = get_auth_config()
    # HttpOnly 쿠키를 Set-Cookie 헤더로 내려준다 (요구사항 1, 4).
    response.set_cookie(
        key=cfg.cookie_name,
        value=token,
        max_age=cfg.session_ttl_seconds,
        httponly=True,
        secure=cfg.cookie_secure,
        samesite=cfg.cookie_samesite,
        domain=cfg.cookie_domain,
        path="/",
    )


def build_auth_router(authenticator: Authenticator) -> APIRouter:
    """authenticator 를 주입받아 인증 라우터를 생성한다."""
    router = APIRouter(prefix="/auth", tags=["auth"])

    @router.post("/login", response_model=ApiResponse)
    def login(body: LoginRequest, response: Response) -> ApiResponse:
        user = authenticator(body.username, body.password)
        if user is None:
            raise UnauthorizedError("아이디 또는 비밀번호가 올바르지 않습니다.")
        token = get_session_store().create(user)
        _set_session_cookie(response, token)
        # 토큰 자체는 본문에 노출하지 않는다(쿠키로만 전달).
        return ApiResponse.ok(result=user, message="로그인 되었습니다.")

    @router.post("/logout", response_model=ApiResponse)
    def logout(request: Request, response: Response) -> ApiResponse:
        cfg = get_auth_config()
        token = request.cookies.get(cfg.cookie_name)
        if token:
            get_session_store().delete(token)        # Redis 세션 폐기
        response.delete_cookie(cfg.cookie_name, path="/")  # 쿠키 제거
        return ApiResponse.ok(message="로그아웃 되었습니다.")

    @router.get("/me", response_model=ApiResponse)
    def me(user: dict = Depends(current_user)) -> ApiResponse:
        return ApiResponse.ok(result=user)

    return router
