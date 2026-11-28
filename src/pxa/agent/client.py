"""Agent HTTP 호출 클라이언트.

다른 에이전트(REST API)를 표준 응답 포맷으로 호출한다.
엔드포인트 주소는 config(agent.endpoints)에 이름으로 등록하며,
주니어 개발자는 ``agent_call("에이전트이름", "/path", payload)`` 만 쓴다.
"""
from __future__ import annotations

import logging
from typing import Any, Optional

import httpx

from ..config import AgentConfig
from ..exceptions import AgentError, AgentTimeoutError

logger = logging.getLogger("pxa")


class AgentHttpClient:
    """이름 기반 에이전트 HTTP 클라이언트 (표준 envelope 자동 해석)."""

    def __init__(self, agent_cfg: AgentConfig):
        self._endpoints = agent_cfg.endpoints
        self._client = httpx.Client(timeout=agent_cfg.http_timeout)

    def call(
        self,
        agent: str,
        path: str,
        payload: Optional[dict[str, Any]] = None,
        *,
        method: str = "POST",
        headers: Optional[dict[str, str]] = None,
    ) -> Any:
        """에이전트 API 를 호출하고 표준 응답의 result 를 반환한다.

        - 전송 실패 -> AgentError(pxa-20008)
        - 타임아웃 -> AgentTimeoutError(pxa-20009)
        - 응답이 표준 포맷이고 success=false -> AgentError(상대 메시지 포함)
        """
        base = self._endpoints.get(agent)
        if base is None:
            raise AgentError(
                f"등록되지 않은 에이전트입니다: {agent} "
                "(config: agent.endpoints 에 추가하세요)"
            )
        url = base.rstrip("/") + "/" + path.lstrip("/")
        try:
            response = self._client.request(
                method, url, json=payload, headers=headers
            )
        except httpx.TimeoutException as exc:
            raise AgentTimeoutError(f"에이전트 '{agent}' 호출 타임아웃") from exc
        except httpx.HTTPError as exc:
            raise AgentError(f"에이전트 '{agent}' 호출 실패: {exc}") from exc

        try:
            body = response.json()
        except ValueError as exc:
            raise AgentError(
                f"에이전트 '{agent}' 응답이 JSON 이 아닙니다 "
                f"(HTTP {response.status_code})"
            ) from exc

        # 표준 응답 포맷(envelope)이면 자동 해석한다.
        if isinstance(body, dict) and "success" in body and "code" in body:
            if not body["success"]:
                raise AgentError(
                    f"에이전트 '{agent}' 오류 [{body.get('code')}] "
                    f"{body.get('message')}"
                )
            return body.get("result")
        return body

    def close(self) -> None:
        self._client.close()
