"""응답 포맷/코드 테스트 (요구사항 5, 6)."""
from pxa import ApiResponse, AppCode


def test_ok_response_format():
    resp = ApiResponse.ok(result={"a": 1}, message="좋아요")
    assert resp.success is True
    assert resp.code == "pxa-10000"
    assert resp.message == "좋아요"
    assert resp.result == {"a": 1}


def test_fail_response_uses_default_message():
    resp = ApiResponse.fail(AppCode.NOT_FOUND)
    assert resp.success is False
    assert resp.code == "pxa-20004"
    assert "찾을 수 없" in resp.message


def test_success_code_is_1xxxx():
    assert AppCode.SUCCESS.code == "pxa-10000"
    assert AppCode.SUCCESS.is_success is True
    assert AppCode.NOT_FOUND.is_success is False


def test_health_returns_success_code(client):
    r = client.get("/health")
    assert r.status_code == 200          # HTTP 는 항상 200 (요구사항 5)
    body = r.json()
    assert body["code"] == "pxa-10000"
    assert body["success"] is True
    assert body["result"]["status"] == "UP"
