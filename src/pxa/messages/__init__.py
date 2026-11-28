"""메시지처리 패키지 공개 API (메시지 중앙관리).

주니어 개발자는 메시지를 코드에 하드코딩하지 않고 메시지 카탈로그에서
key 로 조회한다::

    from pxa.messages import msg

    return ApiResponse.ok(result=item, message=msg("item.created", name=item.name))
"""
from .catalog import (
    get_message,
    load_message_files,
    msg,
    register_messages,
)

__all__ = [
    "msg",
    "get_message",
    "register_messages",
    "load_message_files",
]
