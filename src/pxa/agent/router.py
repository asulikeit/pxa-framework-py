"""Agent 연계 기본 라우터.

프론트엔드(pxa-framework-fe)와의 에이전트 연계를 위해 기본 제공되는
엔드포인트:

- GET  /agent/events?channel=...  : 에이전트 이벤트 SSE 스트림
- POST /agent/publish             : 이벤트 발행
- POST /agent/request             : 에이전트 동기 요청-응답 (Redis 경유)
- POST /agent/tasks               : 에이전트 비동기 작업 전송

모든 엔드포인트는 인증(current_user)이 적용된다(agent.events_auth 로 해제 가능).
"""
from __future__ import annotations

import json
import logging
from typing import Any, Optional

from ..auth import current_user
from ..config import AgentConfig
from ..fastapi import (
    APIRouter,
    BaseModel,
    Depends,
    Query,
    StreamingResponse,
)
from ..response import ApiResponse
from .broker import AgentBroker

logger = logging.getLogger("pxa")


class PublishRequest(BaseModel):
    channel: str
    data: dict[str, Any] = {}


class AgentRequest(BaseModel):
    agent: str
    type: str
    payload: dict[str, Any] = {}
    timeout: Optional[float] = None


class TaskRequest(BaseModel):
    agent: str
    type: str
    payload: dict[str, Any] = {}


def build_agent_router(broker: AgentBroker, agent_cfg: AgentConfig) -> APIRouter:
    """AgentBroker 를 주입받아 기본 agent 라우터를 생성한다."""
    dependencies = [Depends(current_user)] if agent_cfg.events_auth else []
    router = APIRouter(prefix="/agent", tags=["agent"], dependencies=dependencies)

    @router.get("/events")
    def events(channel: str = Query(..., description="구독할 이벤트 채널")):
        """Server-Sent Events 로 에이전트 이벤트를 스트리밍한다."""
        pubsub = broker.raw_pubsub(channel)

        def stream():
            try:
                while True:
                    message = pubsub.get_message(
                        ignore_subscribe_messages=True, timeout=1.0
                    )
                    if message is None:
                        yield ": keep-alive\n\n"
                        continue
                    envelope = json.loads(message["data"])
                    yield f"data: {json.dumps(envelope, ensure_ascii=False)}\n\n"
            finally:
                pubsub.close()

        return StreamingResponse(
            stream(),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    @router.post("/publish", response_model=ApiResponse)
    def publish(body: PublishRequest) -> ApiResponse:
        receivers = broker.publish(body.channel, body.data)
        return ApiResponse.ok(result={"receivers": receivers})

    @router.post("/request", response_model=ApiResponse)
    def request(body: AgentRequest) -> ApiResponse:
        result = broker.request(
            body.agent, body.type, body.payload, timeout=body.timeout
        )
        return ApiResponse.ok(result=result)

    @router.post("/tasks", response_model=ApiResponse)
    def send_task(body: TaskRequest) -> ApiResponse:
        task_id = broker.send_task(body.agent, body.type, body.payload)
        return ApiResponse.ok(result={"task_id": task_id})

    return router
