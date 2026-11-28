"""예외 핸들러 -> 표준 응답 변환 테스트 (API)."""
import pytest

from pxa_common import ApiResponse, NotFoundError, register_exception_handlers
from pxa_common.fastapi import FastAPI, TestClient


@pytest.fixture()
def client():
    app = FastAPI()
    register_exception_handlers(app)

    @app.get("/items/{item_id}", response_model=ApiResponse)
    def get_item(item_id: int):
        if item_id != 1:
            raise NotFoundError(f"item {item_id} 없음")
        return ApiResponse.ok(result={"id": 1})

    @app.get("/boom")
    def boom():
        raise RuntimeError("예상치 못한 오류")

    with TestClient(app, raise_server_exceptions=False) as c:
        yield c


def test_success_envelope(client):
    res = client.get("/items/1")
    assert res.status_code == 200
    assert res.json()["code"] == "pxa-10000"


def test_not_found_becomes_pxa_20004(client):
    res = client.get("/items/999")
    assert res.status_code == 200          # HTTP 는 항상 200
    body = res.json()
    assert body["success"] is False
    assert body["code"] == "pxa-20004"


def test_request_validation_becomes_pxa_20001(client):
    res = client.get("/items/not-a-number")
    body = res.json()
    assert res.status_code == 200
    assert body["code"] == "pxa-20001"


def test_unexpected_error_becomes_pxa_20000(client):
    res = client.get("/boom")
    body = res.json()
    assert res.status_code == 200
    assert body["code"] == "pxa-20000"
