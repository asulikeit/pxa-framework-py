"""실 Redis 세션 저장소 검증 스크립트.

pytest 는 외부 서버 없이 fakeredis 로 돌아가므로, 실제 Redis 연동은
이 스크립트로 확인한다. 로그인 -> Set-Cookie -> 보호 API -> 로그아웃
전 구간을 실 Redis 위에서 검증한다.

    python scripts/verify_redis_session.py

접속정보는 환경변수로 덮어쓸 수 있다:
    PXA_VERIFY_REDIS_HOST / _PORT / _PASSWORD
"""
from __future__ import annotations

import os
import sys

from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from pxa_auth import (
    AuthSettings,
    InMemoryUserStore,
    UserDbSettings,
    build_auth_router,
    current_user,
    get_responder,
    get_session_store,
    hash_password,
    init_auth,
    register_auth_error_handler,
    shutdown_auth,
)

PASSWORD = "s3cret!"


def build_settings() -> AuthSettings:
    env = os.environ.get
    return AuthSettings(
        cookie_secure=False,               # TestClient 는 HTTP 이므로 끈다
        session_ttl_seconds=60,
        redis_host=env("PXA_VERIFY_REDIS_HOST", "localhost"),
        redis_port=int(env("PXA_VERIFY_REDIS_PORT", "6379")),
        redis_password=env("PXA_VERIFY_REDIS_PASSWORD", "CHANGE_ME"),
    )


def build_app() -> FastAPI:
    app = FastAPI()
    register_auth_error_handler(app)
    app.include_router(build_auth_router())

    @app.get("/secure")
    def secure(user: dict = Depends(current_user)):
        return get_responder().ok(result=user)

    return app


def check(label: str, condition: bool) -> bool:
    print(f"  [{'OK ' if condition else 'FAIL'}] {label}")
    return condition


def run() -> int:
    results: list[bool] = []
    settings = build_settings()
    print(f"연결: redis://{settings.redis_host}:{settings.redis_port}")

    init_auth(
        settings,
        user_db=UserDbSettings(),
        user_store=InMemoryUserStore({
            "alice": {
                "id": 1, "username": "alice", "roles": "user",
                "password_hash": hash_password(PASSWORD), "is_active": True,
            },
        }),
    )
    try:
        store = get_session_store()
        results.append(check("Redis 연결(ping)", store.ping()))

        with TestClient(build_app()) as client:
            res = client.post(
                "/auth/login",
                json={"username": "alice", "password": PASSWORD},
            )
            body = res.json()
            set_cookie = res.headers.get("set-cookie", "")
            results.append(check(
                f"로그인 -> {body['code']}", body["success"] is True
            ))
            results.append(check(
                "Set-Cookie 응답헤더에 HttpOnly 쿠키",
                "PXA_SESSION=" in set_cookie and "HttpOnly" in set_cookie,
            ))
            token = client.cookies["PXA_SESSION"]
            results.append(check(
                "토큰은 무작위 문자열(사용자 정보 미노출)",
                len(token) >= 32 and "alice" not in token,
            ))
            results.append(check(
                "응답 본문에 토큰 미노출", token not in res.text
            ))
            results.append(check(
                "Redis 에 세션 저장 + TTL 적용",
                0 < store.ttl(token) <= settings.session_ttl_seconds,
            ))
            results.append(check(
                "쿠키로 보호 API 접근",
                client.get("/secure").json()["result"]["username"] == "alice",
            ))

            client.post("/auth/logout")
            results.append(check(
                "로그아웃 시 Redis 세션 폐기", store.get(token) is None
            ))
            results.append(check(
                "로그아웃 후 접근 차단",
                client.get("/secure").json()["code"] == "pxa-20003",
            ))
    finally:
        shutdown_auth()

    passed = sum(results)
    print(f"\n{passed}/{len(results)} 항목 통과")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(run())
