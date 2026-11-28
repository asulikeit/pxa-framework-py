"""pxa-common 통합 어댑터 테스트 (pxa-common 설치 시에만 수행)."""
import pytest

pxa_common = pytest.importorskip("pxa_common", reason="pxa-common 미설치")


def test_adapter_produces_standard_envelope(make_app):
    from pxa_auth.integrations.pxa_common import use_pxa_common
    from fastapi.testclient import TestClient

    app = make_app()
    use_pxa_common(app)                       # 명시적 한 줄
    with TestClient(app) as client:
        body = client.post(
            "/auth/login", json={"username": "alice", "password": "1234"}
        ).json()
        assert body["success"] is True
        assert body["code"] == "pxa-10000"     # 표준 envelope
        assert set(body) == {"success", "code", "message", "result"}


def test_adapter_maps_error_code_to_appcode(make_app):
    from pxa_auth.integrations.pxa_common import use_pxa_common
    from fastapi.testclient import TestClient

    app = make_app()
    use_pxa_common(app)
    with TestClient(app) as client:
        res = client.get("/secure")
        body = res.json()
        assert res.status_code == 200          # HTTP 는 항상 200
        assert body["success"] is False
        assert body["code"] == "pxa-20003"
        assert body["message"] == "로그인이 필요합니다."
