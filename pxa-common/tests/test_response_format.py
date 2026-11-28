"""표준 응답 포맷 / 코드 테스트."""
from pxa_common import ApiResponse, AppCode, register_messages


def test_ok_response_format():
    res = ApiResponse.ok(result={"a": 1}, message="좋아요")
    assert res.success is True
    assert res.code == "pxa-10000"
    assert res.message == "좋아요"
    assert res.result == {"a": 1}


def test_fail_uses_catalog_message():
    res = ApiResponse.fail(AppCode.NOT_FOUND)
    assert res.success is False
    assert res.code == "pxa-20004"
    assert "찾을 수 없" in res.message


def test_code_classification():
    assert AppCode.SUCCESS.is_success is True
    assert AppCode.NOT_FOUND.is_success is False


def test_catalog_override_applies_to_response():
    register_messages({"pxa-10000": "OK!"})
    try:
        assert ApiResponse.ok().message == "OK!"
    finally:
        register_messages({"pxa-10000": "정상 처리되었습니다."})
