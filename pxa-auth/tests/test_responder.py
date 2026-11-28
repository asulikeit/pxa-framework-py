"""응답 포맷 주입(Responder) 테스트."""
from pxa_auth import DictResponder, set_responder


class MyResponder:
    """개발자가 자신의 응답 규격으로 정의한 Responder."""

    def ok(self, result=None, message=None):
        return {"status": "OK", "data": result, "msg": message}

    def fail(self, code, message, result=None):
        return {"status": "ERROR", "reason": code, "msg": message}


def test_default_responder_shape():
    body = DictResponder().ok(result={"a": 1}, message="좋아요")
    assert body == {
        "success": True, "code": "pxa-10000",
        "message": "좋아요", "result": {"a": 1},
    }


def test_injected_responder_changes_success_body(client):
    set_responder(MyResponder())
    body = client.post(
        "/auth/login", json={"username": "alice", "password": "1234"}
    ).json()
    assert body["status"] == "OK"
    assert body["data"]["username"] == "alice"


def test_injected_responder_changes_error_body(client):
    set_responder(MyResponder())
    body = client.get("/secure").json()
    assert body["status"] == "ERROR"
    assert body["reason"] == "pxa-20003"
