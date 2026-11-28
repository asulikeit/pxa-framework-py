"""인증 API 테스트 (요구사항 1, 4)."""


def test_login_sets_httponly_cookie(client):
    r = client.post("/auth/login", json={"username": "alice", "password": "1234"})
    assert r.status_code == 200
    body = r.json()
    assert body["code"] == "pxa-10000"
    # Set-Cookie 응답헤더 + HttpOnly 확인 (요구사항 4)
    set_cookie = r.headers.get("set-cookie", "")
    assert "PXA_SESSION=" in set_cookie
    assert "HttpOnly" in set_cookie


def test_login_failure_returns_unauthorized(client):
    r = client.post("/auth/login", json={"username": "alice", "password": "wrong"})
    body = r.json()
    assert body["success"] is False
    assert body["code"] == "pxa-20003"


def test_me_requires_authentication(client):
    r = client.get("/auth/me")          # 쿠키 없음
    body = r.json()
    assert body["code"] == "pxa-20003"  # 미인증


def test_login_then_access_protected(client):
    client.post("/auth/login", json={"username": "alice", "password": "1234"})
    # TestClient 는 쿠키를 자동 보관 -> 보호된 엔드포인트 접근 가능
    r = client.get("/auth/me")
    body = r.json()
    assert body["success"] is True
    assert body["result"]["username"] == "alice"


def test_logout_clears_session(client):
    client.post("/auth/login", json={"username": "alice", "password": "1234"})
    client.post("/auth/logout")
    r = client.get("/auth/me")
    assert r.json()["code"] == "pxa-20003"


def test_protected_domain_route(client):
    client.post("/auth/login", json={"username": "alice", "password": "1234"})
    r = client.post("/items/secure")
    assert r.json()["success"] is True
