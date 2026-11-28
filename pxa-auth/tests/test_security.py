"""비밀번호 해시 테스트."""
from pxa_auth import hash_password, verify_password


def test_hash_is_salted_and_verifiable():
    first = hash_password("secret")
    second = hash_password("secret")
    assert first != second                 # salt 로 매번 다른 해시
    assert verify_password("secret", first) is True
    assert verify_password("secret", second) is True


def test_wrong_password_fails():
    assert verify_password("wrong", hash_password("secret")) is False


def test_plaintext_not_stored():
    assert "secret" not in hash_password("secret")


def test_malformed_hash_returns_false():
    assert verify_password("secret", "쓰레기값") is False
    assert verify_password("secret", None) is False
