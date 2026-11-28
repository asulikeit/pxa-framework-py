"""인증 API (login/logout/me) 테스트."""


def _login(client, password="1234"):
    return client.post(
        "/auth/login", json={"username": "alice", "password": password}
    )


def test_login_sets_httponly_cookie(client):
    res = _login(client)
    assert res.status_code == 200                 # HTTP 는 항상 200
    body = res.json()
    assert body["success"] is True
    assert body["code"] == "pxa-10000"
    assert body["message"] == "로그인 되었습니다."   # 메시지 카탈로그 사용
    set_cookie = res.headers.get("set-cookie", "")
    assert "PXA_SESSION=" in set_cookie
    assert "HttpOnly" in set_cookie               # JS 접근 차단


def test_token_not_exposed_in_body(client):
    body = _login(client).json()
    assert "token" not in str(body).lower()


def test_login_failure_returns_pxa_20003(client):
    body = _login(client, password="wrong").json()
    assert body["success"] is False
    assert body["code"] == "pxa-20003"


def test_protected_requires_authentication(client):
    body = client.get("/secure").json()
    assert body["code"] == "pxa-20003"


def test_protected_accessible_after_login(client):
    _login(client)
    body = client.get("/secure").json()
    assert body["success"] is True
    assert body["result"]["username"] == "alice"


def test_me_returns_session(client):
    _login(client)
    assert client.get("/auth/me").json()["result"]["roles"] == ["user"]


def test_logout_revokes_session(client):
    _login(client)
    client.post("/auth/logout")
    assert client.get("/auth/me").json()["code"] == "pxa-20003"


def test_optional_user_allows_anonymous(client):
    assert client.get("/maybe").json()["result"] == {"user": None}
    _login(client)
    assert client.get("/maybe").json()["result"]["user"]["username"] == "alice"


def test_tampered_cookie_rejected(client):
    _login(client)
    client.cookies.clear()                     # 정상 쿠키 제거 후
    client.cookies.set("PXA_SESSION", "tampered-token")   # 위조 토큰만 전송
    assert client.get("/auth/me").json()["code"] == "pxa-20003"


def test_relogin_issues_new_token_and_revokes_old(client, store):
    _login(client)
    first = client.cookies["PXA_SESSION"]
    _login(client)
    second = client.cookies["PXA_SESSION"]

    assert first != second                     # 세션 고정(fixation) 방지
    assert store.get(first) is None            # 이전 세션은 폐기된다
    assert store.get(second) is not None


def test_logout_expires_the_cookie_in_browser(client):
    _login(client)
    set_cookie = client.post("/auth/logout").headers["set-cookie"]
    assert "PXA_SESSION=" in set_cookie
    assert "Max-Age=0" in set_cookie or "expires=" in set_cookie.lower()


def test_logout_without_session_is_safe(client):
    body = client.post("/auth/logout").json()
    assert body["success"] is True
