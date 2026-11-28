"""에러 처리 테스트 (요구사항 5, 7, 11)."""
import pytest

from pxa.exceptions import RequiredFieldError, ValidationError
from pxa.models import User


def test_not_found_returns_pxa_20004(client):
    r = client.get("/items/999")
    assert r.status_code == 200          # HTTP 200 고정
    body = r.json()
    assert body["success"] is False
    assert body["code"] == "pxa-20004"   # 없는 데이터 (요구사항 7)


def test_request_validation_returns_pxa_20001(client):
    # item_id 가 정수가 아니면 요청 검증 실패 -> 표준 포맷으로 변환
    r = client.get("/items/not-a-number")
    body = r.json()
    assert r.status_code == 200
    assert body["code"] == "pxa-20001"
    assert body["success"] is False


def test_required_field_missing_raises():
    # 필수값(email, password_hash) 누락 -> RequiredFieldError (요구사항 7)
    user = User(username="bob")
    with pytest.raises(RequiredFieldError) as exc:
        user.is_valid()
    assert "필수 데이터가 누락" in str(exc.value)
    assert exc.value.code.code == "pxa-20002"


def test_model_validate_rule():
    # 정합성 규칙 위반(이메일 형식) -> ValidationError
    user = User(username="bob", email="invalid", password_hash="x")
    with pytest.raises(ValidationError):
        user.is_valid()


def test_valid_model_passes():
    user = User(username="bob", email="bob@example.com", password_hash="x")
    assert user.is_valid() is True
