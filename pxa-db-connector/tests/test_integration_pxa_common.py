"""pxa-common 통합 어댑터 테스트 (pxa-common 설치 시에만 수행)."""
import pytest

pytest.importorskip("pxa_common", reason="pxa-common 미설치")
pytest.importorskip("fastapi", reason="fastapi 미설치")
pytest.importorskip("httpx", reason="httpx 미설치 (TestClient 의존)")

from pxa_db_connector import NotFoundError, RequiredFieldError   # noqa: E402


def test_error_maps_to_appcode():
    from pxa_db_connector.integrations.pxa_common import to_api_response

    body = to_api_response(NotFoundError("주문 없음"))
    assert body.success is False
    assert body.code == "pxa-20004"
    assert body.message == "주문 없음"


def test_required_field_error_maps_to_20002():
    body = None
    from pxa_db_connector.integrations.pxa_common import to_api_response
    body = to_api_response(RequiredFieldError(["email"]))
    assert body.code == "pxa-20002"
    assert "email" in body.message


def test_handler_returns_http_200_envelope():
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from pxa_db_connector.integrations.pxa_common import use_pxa_common

    app = FastAPI()
    use_pxa_common(app)

    @app.get("/orders/{oid}")
    def get_order(oid: int):
        raise NotFoundError(f"주문 {oid} 없음")

    with TestClient(app, raise_server_exceptions=False) as client:
        res = client.get("/orders/9")
        assert res.status_code == 200          # HTTP 는 항상 200
        assert res.json()["code"] == "pxa-20004"
