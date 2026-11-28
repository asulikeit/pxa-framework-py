"""응답 포맷 주입 지점 (Responder).

pxa-auth 는 응답 포맷을 강제하지 않는다. 라우터는 주입된 Responder 를 통해
결과를 만들며, 개발자는 자신의 응답 규격에 맞는 Responder 를 구현해
``init_auth(responder=...)`` 로 주입하면 된다.

pxa-common 을 함께 쓸 경우 ``pxa_auth.integrations.pxa_common`` 의
어댑터를 사용하면 표준 envelope(ApiResponse)로 응답한다.
"""
from __future__ import annotations

from typing import Any, Optional, Protocol, runtime_checkable

SUCCESS_CODE = "pxa-10000"


@runtime_checkable
class Responder(Protocol):
    """응답 생성 규약."""

    def ok(self, result: Any = None, message: Optional[str] = None) -> Any:
        """성공 응답을 만든다."""
        ...

    def fail(self, code: str, message: str, result: Any = None) -> Any:
        """실패 응답을 만든다."""
        ...


class DictResponder:
    """기본 Responder — 최소 형태의 dict 를 반환한다.

    포맷을 바꾸려면 같은 인터페이스의 클래스를 만들어 주입한다.
    """

    def ok(self, result: Any = None, message: Optional[str] = None) -> dict:
        return {
            "success": True,
            "code": SUCCESS_CODE,
            "message": message or "",
            "result": result,
        }

    def fail(self, code: str, message: str, result: Any = None) -> dict:
        return {
            "success": False,
            "code": code,
            "message": message,
            "result": result,
        }
