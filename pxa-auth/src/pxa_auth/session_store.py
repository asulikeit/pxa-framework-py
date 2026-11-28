"""세션 저장소 (Redis 은닉).

Opaque token(무작위 문자열) -> 사용자 세션 데이터 매핑을 Redis 에 저장한다.
Redis 사용 세부사항은 이 모듈에 캡슐화되어 있어 개발자는 알 필요가 없다.
"""
from __future__ import annotations

import json
import logging
import secrets
from typing import Any, Optional

import redis

from .settings import AuthSettings

logger = logging.getLogger("pxa_auth")


class SessionStore:
    """인증 세션 저장소. 내부적으로 Redis 를 사용한다(은닉)."""

    def __init__(self, settings: AuthSettings, client=None):
        self._settings = settings
        self._ttl = settings.session_ttl_seconds
        self._token_bytes = settings.token_bytes
        self._prefix = settings.key_prefix
        self._client = client or self._build_client(settings)

    @staticmethod
    def _build_client(settings: AuthSettings):
        if settings.redis_url:
            return redis.Redis.from_url(settings.redis_url, decode_responses=True)
        return redis.Redis(
            host=settings.redis_host,
            port=settings.redis_port,
            db=settings.redis_db,
            password=settings.redis_password,
            decode_responses=True,
        )

    def _key(self, token: str) -> str:
        return f"{self._prefix}{token}"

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
        self._client.expire(self._key(token), self._ttl)   # sliding 만료
        return json.loads(raw)

    def delete(self, token: str) -> None:
        """로그아웃 시 세션을 폐기한다."""
        self._client.delete(self._key(token))

    def ttl(self, token: str) -> int:
        """남은 유효시간(초). 없으면 -2."""
        return int(self._client.ttl(self._key(token)))

    def ping(self) -> bool:
        try:
            return bool(self._client.ping())
        except Exception:
            logger.exception("Redis ping 실패")
            return False

    def close(self) -> None:
        try:
            self._client.close()
        except Exception:  # pragma: no cover
            logger.exception("Redis 연결 종료 실패")
