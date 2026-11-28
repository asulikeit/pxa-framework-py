"""메시지 패키지 공개 API."""
from .catalog import (
    get_message,
    load_message_files,
    msg,
    register_messages,
)

__all__ = ["msg", "get_message", "register_messages", "load_message_files"]
