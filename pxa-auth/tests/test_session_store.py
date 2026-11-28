"""세션 저장소(Redis 은닉) 테스트."""


def test_create_returns_opaque_token(store):
    token = store.create({"username": "alice"})
    # 무작위 문자열이며 사용자 정보가 토큰에 노출되지 않는다
    assert isinstance(token, str) and len(token) >= 32
    assert "alice" not in token


def test_get_returns_session_data(store):
    token = store.create({"username": "alice", "roles": ["user"]})
    assert store.get(token) == {"username": "alice", "roles": ["user"]}


def test_unknown_token_returns_none(store):
    assert store.get("no-such-token") is None


def test_delete_revokes_session(store):
    token = store.create({"username": "alice"})
    store.delete(token)
    assert store.get(token) is None


def test_ttl_applied_and_refreshed(store):
    token = store.create({"username": "alice"})
    assert 0 < store.ttl(token) <= 3600
    store.get(token)                       # 접근 시 TTL 갱신(sliding)
    assert 0 < store.ttl(token) <= 3600


def test_tokens_are_unique(store):
    tokens = {store.create({"n": i}) for i in range(20)}
    assert len(tokens) == 20
