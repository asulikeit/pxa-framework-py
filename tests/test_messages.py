"""메시지처리(카탈로그) 테스트."""
from __future__ import annotations

from pxa import ApiResponse, register_messages
from pxa.codes import AppCode
from pxa.messages import msg


def test_default_code_messages_loaded():
    assert msg("pxa-10000") == "정상 처리되었습니다."
    assert msg("pxa-20004") == "데이터를 찾을 수 없습니다."


def test_register_and_format():
    register_messages({"order": {"created": "주문 '{no}' 생성됨"}})
    assert msg("order.created", no="A-1") == "주문 'A-1' 생성됨"


def test_unknown_key_returns_key_or_default():
    assert msg("no.such.key") == "no.such.key"
    assert msg("no.such.key", default="기본값") == "기본값"


def test_response_uses_catalog_override():
    register_messages({"pxa-10000": "OK!"})
    try:
        res = ApiResponse.ok(result=None)
        assert res.message == "OK!"
        fail = ApiResponse.fail(AppCode.NOT_FOUND)
        assert fail.code == "pxa-20004"
    finally:
        # 다른 테스트에 영향 없도록 원복
        register_messages({"pxa-10000": "정상 처리되었습니다."})
