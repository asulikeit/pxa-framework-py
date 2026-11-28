"""저장 전 검증(is_valid) 테스트."""
import pytest
from pxa_db_connector import RequiredFieldError, ValidationError

from tests.conftest import Member


def test_required_field_missing():
    with pytest.raises(RequiredFieldError) as exc:
        Member(username="bob").is_valid()
    assert exc.value.code == "pxa-20002"
    assert "email" in str(exc.value)


def test_blank_string_counts_as_missing():
    with pytest.raises(RequiredFieldError):
        Member(username="   ", email="b@x.com").is_valid()


def test_custom_rule_violation():
    with pytest.raises(ValidationError) as exc:
        Member(username="bob", email="invalid").is_valid()
    assert exc.value.code == "pxa-20001"


def test_valid_model_passes():
    assert Member(username="bob", email="b@x.com").is_valid() is True


def test_to_dict_excludes():
    member = Member(id=1, username="bob", email="b@x.com")
    assert member.to_dict(exclude=("id",)) == {
        "username": "bob", "email": "b@x.com"
    }
