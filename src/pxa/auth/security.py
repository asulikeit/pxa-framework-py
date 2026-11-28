"""비밀번호 해시 유틸 (요구사항 1).

외부 의존성 없이 표준 라이브러리 PBKDF2-HMAC-SHA256 으로 해시/검증한다.
주니어 개발자는 hash_password / verify_password 만 사용하면 된다.
"""
from __future__ import annotations

import hashlib
import hmac
import secrets

_ITERATIONS = 200_000
_ALGO = "sha256"


def hash_password(password: str) -> str:
    """salt 를 포함한 해시 문자열을 반환한다."""
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac(_ALGO, password.encode(), salt, _ITERATIONS)
    return f"pbkdf2_{_ALGO}${_ITERATIONS}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    """저장된 해시와 평문 비밀번호를 안전하게 비교한다."""
    try:
        _, iterations, salt_hex, digest_hex = stored.split("$")
        iterations = int(iterations)
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(digest_hex)
    except (ValueError, AttributeError):
        return False
    actual = hashlib.pbkdf2_hmac(_ALGO, password.encode(), salt, iterations)
    return hmac.compare_digest(actual, expected)
