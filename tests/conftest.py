"""테스트 픽스처 (요구사항 14).

API 위주로 테스트하며 DB 연결은 제외한다(enable_db=False).
세션 저장소·에이전트 브로커(Redis)는 fakeredis 로 대체해 외부 의존 없이 동작한다.
에이전트 연계 라우터(/agent)를 포함해 앱을 구성한다(enable_agent=True).
"""
from __future__ import annotations

import fakeredis
import pytest

from pxa.fastapi import APIRouter, Depends, TestClient

from pxa import ApiResponse, NotFoundError, create_app
from pxa.agent import AgentBroker
from pxa.auth import SessionStore, current_user
from pxa.config import Settings

_FAKE_USERS = {"alice": "1234"}


def _authenticate(username: str, password: str):
    if _FAKE_USERS.get(username) == password:
        return {"username": username, "roles": ["user"]}
    return None


def _build_app():
    settings = Settings()
    settings.auth.cookie_secure = False  # 테스트 클라이언트는 HTTP

    # fakeredis 기반 세션 저장소 / 에이전트 브로커 주입 (실제 Redis 불필요)
    fake_sessions = fakeredis.FakeStrictRedis(decode_responses=True)
    store = SessionStore(settings.redis, settings.auth, client=fake_sessions)

    fake_agent = fakeredis.FakeStrictRedis(decode_responses=True)
    broker = AgentBroker(settings.redis, settings.agent, client=fake_agent)

    app = create_app(
        authenticator=_authenticate,
        settings=settings,
        enable_db=False,
        enable_agent=True,
        session_store=store,
        agent_broker=broker,
    )

    router = APIRouter(prefix="/items", tags=["items"])
    items = {1: {"id": 1, "name": "사과"}}

    @router.get("/{item_id}", response_model=ApiResponse)
    def get_item(item_id: int):
        item = items.get(item_id)
        if item is None:
            raise NotFoundError(f"item {item_id} 없음")
        return ApiResponse.ok(result=item)

    @router.post("/secure", response_model=ApiResponse)
    def secure(user: dict = Depends(current_user)):
        return ApiResponse.ok(result=user)

    app.include_router(router)
    return app


@pytest.fixture()
def client():
    with TestClient(_build_app()) as c:
        yield c
