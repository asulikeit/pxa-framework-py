"""pxa-auth 사용 설정.

이 패키지는 **설정 파일을 직접 읽지 않는다.** 설정 관리는 개발자(또는
pxa-common 같은 별도 패키지)의 몫이고, pxa-auth 는 아래 ``AuthSettings``
객체만 받아서 동작한다.

    from pxa_auth import AuthSettings, init_auth

    init_auth(AuthSettings(
        cookie_secure=False,
        session_ttl_seconds=1800,
        redis_host=my_config["redis"]["host"],
    ))
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class AuthSettings:
    """pxa-auth API 를 쓰기 위해 개발자가 채우는 설정."""

    # ---- 세션 쿠키 ----
    cookie_name: str = "PXA_SESSION"
    cookie_secure: bool = True          # 운영(HTTPS)에서는 True
    cookie_samesite: str = "lax"
    cookie_domain: Optional[str] = None
    cookie_path: str = "/"

    # ---- 토큰/세션 ----
    session_ttl_seconds: int = 3600     # Redis TTL (초)
    token_bytes: int = 32               # opaque token 바이트 수
    key_prefix: str = "pxa:session:"    # Redis key 접두어

    # ---- Redis 접속 (redis_client 를 직접 주입하면 무시된다) ----
    redis_url: Optional[str] = None     # 지정 시 host/port 보다 우선
    redis_host: str = "localhost"
    redis_port: int = 6379
    redis_db: int = 0
    redis_password: Optional[str] = None

    # ---- 메시지 재정의 (key 는 messages.DEFAULT_MESSAGES 참고) ----
    messages: dict = field(default_factory=dict)
