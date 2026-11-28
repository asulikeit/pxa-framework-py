"""테스트 픽스처.

실제 Redis 없이 fakeredis 로, 다른 pxa 패키지 없이 단독으로 검증한다.
"""
from __future__ import annotations

import fakeredis
import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from pxa_auth import (
    AuthSettings,
    SessionStore,
    build_auth_router,
    current_user,
    init_auth,
    optional_user,
    register_auth_error_handler,
    shutdown_auth,
)

_USERS = {"alice": "1234"}


def _authenticate(username: str, password: str):
    if _USERS.get(username) == password:
        return {"username": username, "roles": ["user"]}
    return None


@pytest.fixture()
def settings() -> AuthSettings:
    # 테스트 클라이언트는 HTTP 이므로 secure 쿠키를 끈다
    return AuthSettings(cookie_secure=False)


@pytest.fixture()
def store(settings) -> SessionStore:
    fake = fakeredis.FakeStrictRedis(decode_responses=True)
    session_store = init_auth(settings, redis_client=fake)
    yield session_store
    shutdown_auth()


@pytest.fixture()
def make_app(store):
    """responder 를 바꿔가며 앱을 만들 수 있는 팩토리."""

    def _make() -> FastAPI:
        app = FastAPI()
        register_auth_error_handler(app)
        app.include_router(build_auth_router(_authenticate))

        @app.get("/secure")
        def secure(user: dict = Depends(current_user)):
            from pxa_auth import get_responder
            return get_responder().ok(result=user)

        @app.get("/maybe")
        def maybe(user: dict = Depends(optional_user)):
            from pxa_auth import get_responder
            return get_responder().ok(result={"user": user})

        return app

    return _make


@pytest.fixture()
def client(make_app):
    with TestClient(make_app()) as test_client:
        yield test_client
