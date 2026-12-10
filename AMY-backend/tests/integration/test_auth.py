from app.core.config import get_settings
from tests.conftest import CLIENT_HEADER


def test_signup_login_me_logout(client):
    response = client.post(
        "/api/v1/auth/signup",
        json={
            "email": "Ana@Example.com",
            "password": "s3cret-pass",
            "full_name": "Ana",
            "workspace_name": "Ana Co",
        },
        headers=CLIENT_HEADER,
    )
    assert response.status_code == 200
    cookie = response.cookies.get(get_settings().session_cookie_name)
    assert cookie
    assert "httponly" in response.headers["set-cookie"].lower()
    assert "samesite=lax" in response.headers["set-cookie"].lower()

    me = client.get("/api/v1/auth/me").json()["data"]
    assert me["user"]["email"] == "ana@example.com"
    assert me["workspaces"][0]["name"] == "Ana Co"
    assert me["workspaces"][0]["role"] == "owner"
    assert "password_hash" not in str(me)

    client.post("/api/v1/auth/logout", headers=CLIENT_HEADER)
    client.cookies.clear()
    assert client.get("/api/v1/auth/me").status_code == 401

    login = client.post(
        "/api/v1/auth/login",
        json={"email": "ana@example.com", "password": "s3cret-pass"},
        headers=CLIENT_HEADER,
    )
    assert login.status_code == 200


def test_wrong_password_and_unknown_user_look_the_same(client, account):
    wrong = client.post(
        "/api/v1/auth/login", json={"email": account.email, "password": "nope-12345"}, headers=CLIENT_HEADER
    )
    unknown = client.post(
        "/api/v1/auth/login", json={"email": "ghost@x.test", "password": "nope-12345"}, headers=CLIENT_HEADER
    )
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json()["error"]["message"] == unknown.json()["error"]["message"]


def test_duplicate_email_and_weak_password(client, account):
    dup = client.post(
        "/api/v1/auth/signup", json={"email": account.email, "password": "another-1"}, headers=CLIENT_HEADER
    )
    assert dup.status_code == 409
    weak = client.post(
        "/api/v1/auth/signup", json={"email": "weak@x.test", "password": "12345678"}, headers=CLIENT_HEADER
    )
    assert weak.status_code == 400
    assert weak.json()["error"]["code"] == "WEAK_PASSWORD"


def test_password_change_signs_out_other_sessions(client, account):
    old_token = account.token
    response = account.put(
        "/api/v1/auth/password", json={"current_password": "correct-horse-1", "new_password": "new-horse-22"}
    )
    assert response.status_code == 200
    client.cookies.clear()
    assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {old_token}"}).status_code == 401


def test_tampered_token_rejected(client, account):
    token = account.token[:-2] + ("aa" if not account.token.endswith("aa") else "bb")
    assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"}).status_code == 401


def test_login_rate_limit(client, monkeypatch):
    monkeypatch.setenv("RATE_LIMIT_ENABLED", "true")
    monkeypatch.setenv("RATE_LIMIT_AUTH_PER_MINUTE", "3")
    get_settings.cache_clear()
    codes = [
        client.post(
            "/api/v1/auth/login", json={"email": "a@b.test", "password": "whatever-1"}, headers=CLIENT_HEADER
        ).status_code
        for _ in range(5)
    ]
    assert codes[:3] == [401, 401, 401]
    assert codes[3:] == [429, 429]


def test_auth_config_is_public(client):
    data = client.get("/api/v1/auth/config").json()["data"]
    assert data["allow_signup"] is True
    assert data["google_enabled"] is False
