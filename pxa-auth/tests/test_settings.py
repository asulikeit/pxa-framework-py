"""설정(AuthSettings) 테스트 — 설정 파일은 개발자 몫이다."""
from pxa_auth import AuthSettings, message


def test_defaults_are_production_safe():
    cfg = AuthSettings()
    assert cfg.cookie_secure is True          # 기본은 HTTPS 전용
    assert cfg.cookie_name == "PXA_SESSION"
    assert cfg.session_ttl_seconds == 3600
    assert cfg.token_bytes == 32


def test_developer_supplies_own_values():
    # 개발자가 자신의 config 체계에서 값을 뽑아 넣는 방식
    my_config = {"redis": {"host": "redis.internal", "port": 6380}}
    cfg = AuthSettings(
        redis_host=my_config["redis"]["host"],
        redis_port=my_config["redis"]["port"],
        session_ttl_seconds=900,
    )
    assert cfg.redis_host == "redis.internal"
    assert cfg.redis_port == 6380
    assert cfg.session_ttl_seconds == 900


def test_messages_can_be_overridden(store, settings):
    assert message("login_ok") == "로그인 되었습니다."
    settings.messages = {"login_ok": "환영합니다!"}
    assert message("login_ok") == "환영합니다!"
