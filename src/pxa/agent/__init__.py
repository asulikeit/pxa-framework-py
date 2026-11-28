"""Agent 연계 패키지 공개 API (Redis 연계 은닉).

주니어 개발자는 아래 함수만 사용한다. Redis/HTTP 세부사항은
프레임워크가 처리한다::

    from pxa.agent import publish, subscribe, send_task, on_task, request, agent_call

    # 이벤트 발행/구독
    publish("loan.approved", {"loan_id": 1})
    subscribe("loan.approved", lambda data: print(data))

    # 비동기 작업 전송 / 소비
    send_task("credit-agent", "evaluate", {"user_id": 7})
    on_task("my-agent", handle_task)

    # 동기 요청-응답 (타임아웃 지원)
    result = request("credit-agent", "evaluate", {"user_id": 7}, timeout=5)

    # 다른 에이전트 REST API 호출 (config: agent.endpoints)
    result = agent_call("credit-agent", "/evaluate", {"user_id": 7})
"""
from __future__ import annotations

from typing import Any, Optional

from .broker import AgentBroker, Handler
from .client import AgentHttpClient
from .router import build_agent_router

_broker: Optional[AgentBroker] = None
_http: Optional[AgentHttpClient] = None

# 앱 시작(init_agent) 전에 등록된 subscribe/on_task 를 보관했다가
# 브로커 초기화 시점에 일괄 적용한다 (주니어는 모듈 최상단에서 등록 가능).
_pending: list[tuple[str, str, Handler]] = []


def init_agent(broker: AgentBroker, http: AgentHttpClient) -> None:
    """create_app 시점에 브로커/HTTP 클라이언트를 등록한다(내부용)."""
    global _broker, _http
    _broker = broker
    _http = http
    for kind, name, handler in _pending:
        if kind == "subscribe":
            broker.subscribe(name, handler)
        else:
            broker.on_task(name, handler)
    _pending.clear()


def shutdown_agent() -> None:
    """앱 종료 시 자원 정리(내부용)."""
    global _broker, _http
    if _broker is not None:
        _broker.close()
    if _http is not None:
        _http.close()
    _broker = None
    _http = None


def get_broker() -> AgentBroker:
    if _broker is None:
        raise RuntimeError(
            "AgentBroker 가 초기화되지 않았습니다. "
            "create_app(enable_agent=True) 로 앱을 생성하세요."
        )
    return _broker


def get_http_client() -> AgentHttpClient:
    if _http is None:
        raise RuntimeError("AgentHttpClient 가 초기화되지 않았습니다.")
    return _http


# ---- 주니어 개발자용 편의 함수 --------------------------------------
def publish(channel: str, data: dict[str, Any]) -> int:
    """이벤트를 채널에 발행한다."""
    return get_broker().publish(channel, data)


def subscribe(channel: str, handler: Handler) -> None:
    """채널을 구독한다(백그라운드에서 handler 호출).

    앱 시작 전에 호출하면 시작 시점에 자동 적용된다.
    """
    if _broker is None:
        _pending.append(("subscribe", channel, handler))
        return
    _broker.subscribe(channel, handler)


def send_task(
    agent: str, task_type: str, payload: Optional[dict[str, Any]] = None
) -> str:
    """비동기 작업을 대상 에이전트 큐로 보낸다. task_id 반환."""
    return get_broker().send_task(agent, task_type, payload)


def on_task(agent: str, handler: Handler) -> None:
    """내 에이전트 큐의 작업을 처리할 handler 를 등록한다.

    앱 시작 전에 호출하면 시작 시점에 자동 적용된다.
    """
    if _broker is None:
        _pending.append(("on_task", agent, handler))
        return
    _broker.on_task(agent, handler)


def request(
    agent: str,
    task_type: str,
    payload: Optional[dict[str, Any]] = None,
    timeout: Optional[float] = None,
) -> Any:
    """동기 요청-응답. 타임아웃 시 AgentTimeoutError(pxa-20009)."""
    return get_broker().request(agent, task_type, payload, timeout)


def agent_call(
    agent: str,
    path: str,
    payload: Optional[dict[str, Any]] = None,
    *,
    method: str = "POST",
) -> Any:
    """다른 에이전트의 REST API 를 호출한다 (config: agent.endpoints)."""
    return get_http_client().call(agent, path, payload, method=method)


__all__ = [
    "AgentBroker",
    "AgentHttpClient",
    "build_agent_router",
    "init_agent",
    "shutdown_agent",
    "get_broker",
    "get_http_client",
    "publish",
    "subscribe",
    "send_task",
    "on_task",
    "request",
    "agent_call",
]
