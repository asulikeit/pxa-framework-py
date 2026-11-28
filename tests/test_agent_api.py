"""Agent 연계 테스트 (fakeredis 사용, 실제 Redis/DB 불필요)."""
from __future__ import annotations

import fakeredis
import pytest

from pxa.agent import AgentBroker
from pxa.config import Settings
from pxa.exceptions import AgentTimeoutError


def _login(client):
    return client.post(
        "/auth/login", json={"username": "alice", "password": "1234"}
    )


# ---- /agent 기본 라우터 ------------------------------------------------
def test_agent_router_requires_auth(client):
    res = client.post("/agent/publish", json={"channel": "c1", "data": {}})
    body = res.json()
    assert res.status_code == 200
    assert body["success"] is False
    assert body["code"] == "pxa-20003"


def test_agent_publish_and_task_api(client):
    _login(client)

    res = client.post(
        "/agent/publish", json={"channel": "c1", "data": {"a": 1}}
    )
    body = res.json()
    assert body["success"] is True
    assert body["code"] == "pxa-10000"

    res = client.post(
        "/agent/tasks",
        json={"agent": "worker-1", "type": "job", "payload": {"x": 1}},
    )
    body = res.json()
    assert body["success"] is True
    assert body["result"]["task_id"]


# ---- 브로커 단위 (request/reply, 작업큐) --------------------------------
@pytest.fixture()
def broker():
    settings = Settings()
    fake = fakeredis.FakeStrictRedis(decode_responses=True)
    b = AgentBroker(settings.redis, settings.agent, client=fake)
    yield b
    b.close()


def test_send_and_receive_task(broker):
    task_id = broker.send_task("my-agent", "hello", {"v": 42})
    task = broker.receive_task("my-agent", timeout=1)
    assert task is not None
    assert task["id"] == task_id
    assert task["type"] == "hello"
    assert task["payload"] == {"v": 42}


def test_request_reply_roundtrip(broker):
    broker.on_task("echo-agent", lambda payload: {"echo": payload})
    result = broker.request("echo-agent", "echo", {"hello": "world"}, timeout=5)
    assert result == {"echo": {"hello": "world"}}


def test_request_timeout(broker):
    with pytest.raises(AgentTimeoutError):
        broker.request("no-such-agent", "job", {}, timeout=1)
