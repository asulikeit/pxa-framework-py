"""세션 저장소 (요구사항 1, 13).

Opaque token -> 사용자 세션 데이터 매핑을 Redis 에 저장한다.
Redis 사용 세부사항은 이 모듈 안에 캡슐화되어 있어 개발자는 알 필요가 없다.
TTL 은 config(auth.session_ttl_seconds)로 관리된다.
"""
from __future__ import annotations

import json
import logging
import secrets
from typing import Any, Optional

import redis

from ..config import AuthConfig, RedisConfig

logger = logging.getLogger("pxa")

_KEY_PREFIX = "pxa:session:"


class SessionStore:
    """인증 세션 저장소. 내부적으로 Redis 를 사용한다(은닉)."""

    def __init__(self, redis_cfg: RedisConfig, auth_cfg: AuthConfig, client=None):
        self._ttl = auth_cfg.session_ttl_seconds
        self._token_bytes = auth_cfg.token_bytes
        # client 주입 지원(테스트에서 fakeredis 사용 가능)
        self._client = client or redis.Redis(
            host=redis_cfg.host,
            port=redis_cfg.port,
            db=redis_cfg.db,
            password=redis_cfg.password,
            decode_responses=True,
        )

    @staticmethod
    def _key(token: str) -> str:
        return f"{_KEY_PREFIX}{token}"

    def create(self, data: dict[str, Any]) -> str:
        """무작위 opaque token 을 생성하고 세션 데이터를 저장한다."""
        token = secrets.token_urlsafe(self._token_bytes)
        self._client.set(self._key(token), json.dumps(data), ex=self._ttl)
        return token

    def get(self, token: str) -> Optional[dict[str, Any]]:
        """토큰으로 세션 데이터를 조회한다. 접근 시 TTL 을 갱신한다."""
        raw = self._client.get(self._key(token))
        if raw is None:
            return None
        self._client.expire(self._key(token), self._ttl)  # sliding 만료
        return json.loads(raw)

    def delete(self, token: str) -> None:
        """로그아웃 시 세션을 폐기한다."""
        self._client.delete(self._key(token))

    def ping(self) -> bool:
        try:
            return bool(self._client.ping())
        except Exception:
            logger.exception("Redis ping 실패")
            return False
