"""애플리케이션 코드 정의 (요구사항 5, 11).

모든 HTTP 응답은 200 으로 내려가며, 정상/비정상 여부는
애플리케이션 코드(pxa-1xxxx / pxa-2xxxx)로 구분한다.

  - pxa-10000 : 정상
  - pxa-2xxxx : 비정상(에러)

새로운 에러코드가 필요하면 이 Enum 에만 추가하면 된다.
"""
from __future__ import annotations

from enum import Enum


class AppCode(str, Enum):
    """애플리케이션 코드. (코드, 기본 메시지, HTTP 상태) 를 함께 보유한다."""

    # ---- 정상 ----
    SUCCESS = ("pxa-10000", "정상 처리되었습니다.", 200)

    # ---- 비정상 (공통) ----
    UNKNOWN_ERROR = ("pxa-20000", "알 수 없는 오류가 발생했습니다.", 200)
    VALIDATION_ERROR = ("pxa-20001", "요청 데이터 검증에 실패했습니다.", 200)
    REQUIRED_FIELD_MISSING = ("pxa-20002", "필수 데이터가 누락되었습니다.", 200)
    UNAUTHORIZED = ("pxa-20003", "인증이 필요합니다.", 200)
    NOT_FOUND = ("pxa-20004", "데이터를 찾을 수 없습니다.", 200)
    FORBIDDEN = ("pxa-20005", "권한이 없습니다.", 200)
    DB_ERROR = ("pxa-20006", "데이터베이스 처리 중 오류가 발생했습니다.", 200)
    DUPLICATED = ("pxa-20007", "이미 존재하는 데이터입니다.", 200)
    # ---- 에이전트 연계 ----
    AGENT_ERROR = ("pxa-20008", "에이전트 연계 처리 중 오류가 발생했습니다.", 200)
    AGENT_TIMEOUT = ("pxa-20009", "에이전트 응답 대기 시간이 초과되었습니다.", 200)

    def __new__(cls, code: str, message: str, http_status: int):
        obj = str.__new__(cls, code)
        obj._value_ = code
        obj.code = code
        obj.message = message
        obj.http_status = http_status
        return obj

    @property
    def is_success(self) -> bool:
        return self.code.startswith("pxa-1")
