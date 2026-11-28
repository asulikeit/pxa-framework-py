"""요청 로깅 미들웨어 테스트 (API)."""
import pytest

from pxa_common import (
    ApiResponse,
    RequestLoggingMiddleware,
    register_exception_handlers,
)
from pxa_common.fastapi import FastAPI, TestClient


@pytest.fixture()
def client():
    app = FastAPI()
    app.add_middleware(RequestLoggingMiddleware)
    register_exception_handlers(app)

    @app.get("/ping")
    def ping():
        return ApiResponse.ok(result="pong")

    @app.get("/boom")
    def boom():
        raise RuntimeError("실패")

    with TestClient(app, raise_server_exceptions=False) as test_client:
        yield test_client


def test_request_id_header_is_added(client):
    res = client.get("/ping")
    assert res.status_code == 200
    assert len(res.headers["x-request-id"]) == 12


def test_request_id_is_unique_per_request(client):
    first = client.get("/ping").headers["x-request-id"]
    second = client.get("/ping").headers["x-request-id"]
    assert first != second


def test_middleware_does_not_swallow_errors(client, caplog):
    # 예외가 나도 표준 에러응답(HTTP 200 + pxa-20000)이 유지된다
    res = client.get("/boom")
    assert res.status_code == 200
    assert res.json()["code"] == "pxa-20000"


def test_internal_error_message_is_not_leaked(client):
    # 내부 예외 메시지가 클라이언트로 새어나가면 안 된다
    body = client.get("/boom").json()
    assert "실패" not in body["message"]
    assert "RuntimeError" not in str(body)
