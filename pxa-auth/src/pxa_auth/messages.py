"""기본 메시지.

``AuthSettings.messages`` 로 재정의할 수 있다.
별도의 메시지 관리 체계(pxa-common 등)를 쓰더라도 이 패키지는 의존하지 않는다.
"""
from __future__ import annotations

DEFAULT_MESSAGES: dict[str, str] = {
    "login_ok": "로그인 되었습니다.",
    "logout_ok": "로그아웃 되었습니다.",
    "login_failed": "아이디 또는 비밀번호가 올바르지 않습니다.",
    "login_required": "로그인이 필요합니다.",
    "session_expired": "세션이 만료되었거나 유효하지 않습니다.",
}


def resolve(messages: dict, key: str) -> str:
    """설정에서 재정의한 메시지를 우선 사용한다."""
    return (messages or {}).get(key) or DEFAULT_MESSAGES.get(key, key)
