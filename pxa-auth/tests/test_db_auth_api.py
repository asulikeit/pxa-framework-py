"""DB 사용자 저장소로 로그인하는 API 테스트.

``build_auth_router()`` 에 authenticator 를 넘기지 않으면 ``init_auth`` 에
등록한 사용자 저장소로 인증한다. 외부 DB 서버에는 붙지 않는다.
"""
import fakeredis
import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from pxa_auth import (
    AuthSettings,
    InMemoryUserStore,
    UserDbSettings,
    build_auth_router,
    current_user,
    get_responder,
    hash_password,
    init_auth,
    register_auth_error_handler,
    shutdown_auth,
)

_PASSWORD = "s3cret!"


@pytest.fixture()
def client():
    user_store = InMemoryUserStore({
        "alice": {
            "id": 1,
            "username": "alice",
            "roles": "user",
            "password_hash": hash_password(_PASSWORD),
            "is_active": True,
        },
    })
    init_auth(
        AuthSettings(cookie_secure=False),
        redis_client=fakeredis.FakeStrictRedis(decode_responses=True),
        user_db=UserDbSettings(),          # 기본값: postgresql
        user_store=user_store,             # 실제 조회는 인메모리 저장소가 대신
    )
    app = FastAPI()
    register_auth_error_handler(app)
    app.include_router(build_auth_router())   # authenticator 주입 없음

    @app.get("/secure")
    def secure(user: dict = Depends(current_user)):
        return get_responder().ok(result=user)

    with TestClient(app) as test_client:
        yield test_client
    shutdown_auth()


def _login(client, password=_PASSWORD):
    return client.post(
        "/auth/login", json={"username": "alice", "password": password}
    )


def test_db_backed_login_succeeds(client):
    body = _login(client).json()
    assert body["success"] is True
    assert body["result"] == {"id": 1, "username": "alice", "roles": "user"}


def test_password_hash_is_not_returned(client):
    assert "password_hash" not in str(_login(client).json())


def test_wrong_password_returns_pxa_20003(client):
    assert _login(client, "nope").json()["code"] == "pxa-20003"


def test_unknown_user_gives_the_same_answer(client):
    # 사용자 존재 여부가 응답으로 드러나면 안 된다
    unknown = client.post(
        "/auth/login", json={"username": "ghost", "password": _PASSWORD}
    ).json()
    wrong = _login(client, "nope").json()
    assert unknown["code"] == wrong["code"] == "pxa-20003"
    assert unknown["message"] == wrong["message"]


def test_session_works_after_db_login(client):
    _login(client)
    assert client.get("/secure").json()["result"]["username"] == "alice"


def test_missing_user_store_reports_setup_error():
    init_auth(
        AuthSettings(cookie_secure=False),
        redis_client=fakeredis.FakeStrictRedis(decode_responses=True),
    )
    app = FastAPI()
    app.include_router(build_auth_router())
    try:
        with TestClient(app) as test_client:
            # 설정 누락은 애매한 500 이 아니라 원인을 말하는 예외로 드러난다
            with pytest.raises(RuntimeError, match="사용자 저장소"):
                test_client.post(
                    "/auth/login", json={"username": "a", "password": "b"}
                )
    finally:
        shutdown_auth()
