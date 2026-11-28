"""Agent 연계 브로커 (Redis 연계 은닉).

에이전트 간 연계에 필요한 Redis 사용(pub/sub, 작업큐, request/reply)을
모두 이 모듈에 캡슐화한다. 주니어 개발자는 Redis 를 직접 다루지 않고
``pxa.agent`` 의 함수만 사용한다.

제공 패턴:
- publish / subscribe : 이벤트 브로드캐스트 (Redis Pub/Sub)
- send_task / on_task : 비동기 작업 큐 (Redis List, BRPOP)
- request / on_task   : 동기 요청-응답 (작업큐 + reply 큐, 타임아웃 지원)
"""
from __future__ import annotations

import json
import logging
import threading
import time
import uuid
from typing import Any, Callable, Optional

import redis

from ..config import AgentConfig, RedisConfig
from ..exceptions import AgentError, AgentTimeoutError

logger = logging.getLogger("pxa")

# 이벤트/작업 핸들러 시그니처: payload(dict) -> 결과(any, reply 시 사용)
Handler = Callable[[dict[str, Any]], Any]

_REPLY_TTL_SECONDS = 60


class AgentBroker:
    """에이전트 연계 브로커. 내부적으로 Redis 를 사용한다(은닉)."""

    def __init__(
        self,
        redis_cfg: RedisConfig,
        agent_cfg: AgentConfig,
        client=None,
    ):
        self._cfg = agent_cfg
        self._ns = agent_cfg.namespace
        # client 주입 지원(테스트에서 fakeredis 사용 가능)
        self._client = client or redis.Redis(
            host=redis_cfg.host,
            port=redis_cfg.port,
            db=redis_cfg.db,
            password=redis_cfg.password,
            decode_responses=True,
        )
        self._stop = threading.Event()
        self._threads: list[threading.Thread] = []

    # ---- key 네이밍 (은닉) ------------------------------------------
    def _channel(self, name: str) -> str:
        return f"{self._ns}:agent:ch:{name}"

    def _queue(self, name: str) -> str:
        return f"{self._ns}:agent:q:{name}"

    def _reply_key(self, task_id: str) -> str:
        return f"{self._ns}:agent:reply:{task_id}"

    # ---- 이벤트 브로드캐스트 (Pub/Sub) ------------------------------
    def publish(self, channel: str, data: dict[str, Any]) -> int:
        """이벤트를 채널에 발행한다. 수신자 수를 반환한다."""
        envelope = {"channel": channel, "data": data, "ts": time.time()}
        return self._client.publish(self._channel(channel), json.dumps(envelope))

    def subscribe(self, channel: str, handler: Handler) -> None:
        """채널을 구독하고 수신 이벤트마다 handler(data) 를 호출한다.

        백그라운드 스레드에서 동작하며 handler 예외는 로깅 후 계속된다.
        """
        pubsub = self._client.pubsub()
        pubsub.subscribe(self._channel(channel))

        def _loop() -> None:
            while not self._stop.is_set():
                message = pubsub.get_message(
                    ignore_subscribe_messages=True, timeout=1.0
                )
                if message is None:
                    continue
                try:
                    envelope = json.loads(message["data"])
                    handler(envelope.get("data", {}))
                except Exception:
                    logger.exception("agent subscribe handler 오류: %s", channel)
            pubsub.close()

        self._start_thread(_loop, f"pxa-agent-sub-{channel}")

    def raw_pubsub(self, channel: str):
        """SSE 등 스트리밍 용도의 저수준 pubsub (프레임워크 내부용)."""
        pubsub = self._client.pubsub()
        pubsub.subscribe(self._channel(channel))
        return pubsub

    # ---- 작업 큐 (List / BRPOP) -------------------------------------
    def send_task(
        self,
        agent: str,
        task_type: str,
        payload: Optional[dict[str, Any]] = None,
        *,
        reply_to: Optional[str] = None,
    ) -> str:
        """대상 에이전트의 작업 큐에 작업을 넣는다. task_id 를 반환한다."""
        task_id = uuid.uuid4().hex
        envelope = {
            "id": task_id,
            "type": task_type,
            "payload": payload or {},
            "reply_to": reply_to,
            "ts": time.time(),
        }
        self._client.lpush(self._queue(agent), json.dumps(envelope))
        return task_id

    def receive_task(
        self, agent: str, timeout: float = 1.0
    ) -> Optional[dict[str, Any]]:
        """작업 큐에서 작업 하나를 꺼낸다(블로킹, 없으면 None)."""
        item = self._client.brpop(self._queue(agent), timeout=timeout)
        if item is None:
            return None
        _, raw = item
        return json.loads(raw)

    def on_task(self, agent: str, handler: Handler) -> None:
        """작업 큐 소비자(worker)를 백그라운드 스레드로 시작한다.

        handler 의 반환값은 request() 호출자에게 응답으로 전달된다.
        """

        def _loop() -> None:
            while not self._stop.is_set():
                try:
                    task = self.receive_task(agent, timeout=1.0)
                except Exception:
                    logger.exception("agent 작업 수신 오류: %s", agent)
                    time.sleep(1.0)
                    continue
                if task is None:
                    continue
                self._handle_task(task, handler)

        self._start_thread(_loop, f"pxa-agent-worker-{agent}")

    def _handle_task(self, task: dict[str, Any], handler: Handler) -> None:
        reply_to = task.get("reply_to")
        try:
            result = handler(task["payload"])
            reply = {"success": True, "result": result}
        except Exception as exc:  # 작업 실패도 응답으로 전달
            logger.exception("agent 작업 처리 오류: type=%s", task.get("type"))
            reply = {"success": False, "error": str(exc)}
        if reply_to:
            self._client.lpush(reply_to, json.dumps(reply, default=str))
            self._client.expire(reply_to, _REPLY_TTL_SECONDS)

    # ---- 동기 요청-응답 ----------------------------------------------
    def request(
        self,
        agent: str,
        task_type: str,
        payload: Optional[dict[str, Any]] = None,
        timeout: Optional[float] = None,
    ) -> Any:
        """대상 에이전트에 요청을 보내고 응답을 기다린다.

        타임아웃 시 AgentTimeoutError(pxa-20009),
        상대 에이전트 처리 실패 시 AgentError(pxa-20008).
        """
        wait = timeout or self._cfg.request_timeout
        task_id = uuid.uuid4().hex
        reply_key = self._reply_key(task_id)
        envelope = {
            "id": task_id,
            "type": task_type,
            "payload": payload or {},
            "reply_to": reply_key,
            "ts": time.time(),
        }
        self._client.lpush(self._queue(agent), json.dumps(envelope))
        item = self._client.brpop(reply_key, timeout=wait)
        if item is None:
            raise AgentTimeoutError(
                f"에이전트 '{agent}' 응답 대기 시간({wait}s)이 초과되었습니다."
            )
        _, raw = item
        reply = json.loads(raw)
        if not reply.get("success"):
            raise AgentError(f"에이전트 '{agent}' 처리 실패: {reply.get('error')}")
        return reply.get("result")

    # ---- 수명 관리 ----------------------------------------------------
    def _start_thread(self, target: Callable[[], None], name: str) -> None:
        thread = threading.Thread(target=target, name=name, daemon=True)
        thread.start()
        self._threads.append(thread)

    def ping(self) -> bool:
        try:
            return bool(self._client.ping())
        except Exception:
            logger.exception("Agent Redis ping 실패")
            return False

    def close(self) -> None:
        """앱 종료 시 백그라운드 스레드를 정리한다."""
        self._stop.set()
        for thread in self._threads:
            thread.join(timeout=2.0)
        self._threads.clear()
