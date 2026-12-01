from tests.conftest import PASSWORD, Client


def test_login_logout_session_required(app, make_client):
    c = make_client("a@example.org")
    assert c.get("/api/v1/auth/me").status_code == 200
    assert c.post("/api/v1/auth/logout").status_code == 200
    assert c.get("/api/v1/documents").status_code == 401  # AUTH-01 : session révoquée


def test_documents_require_authentication(app):
    anon = Client(app)
    assert anon.get("/api/v1/documents").status_code == 401
    assert anon.get("/api/v1/search?q=test").status_code == 401
    assert anon.get("/api/v1/stats").status_code == 401


def test_generic_login_error_does_not_reveal_account(app, make_client):
    make_client("real@example.org")
    anon = Client(app)
    wrong_pw = anon.login("real@example.org", "Mauvais-mot-de-passe-1")
    unknown = anon.login("nobody@example.org", "Mauvais-mot-de-passe-1")
    assert wrong_pw.status_code == unknown.status_code == 401
    assert wrong_pw.json()["error"]["code"] == unknown.json()["error"]["code"] == "INVALID_CREDENTIALS"
    assert wrong_pw.json()["error"]["message"] == unknown.json()["error"]["message"]


def test_disabled_account_cannot_open_session(app, make_client):
    make_client("off@example.org", active=False)
    r = Client(app).login("off@example.org")
    assert r.status_code == 401 and r.json()["error"]["code"] == "INVALID_CREDENTIALS"  # AUTH-03 / AUTH-04


def test_cookie_flags(app, make_client):
    make_client("c@example.org")
    r = Client(app).http.post("/api/v1/auth/login", json={"email": "c@example.org", "password": PASSWORD})
    cookies = r.headers.get_list("set-cookie")
    session = next(c for c in cookies if c.startswith("docuscan_session="))
    assert "HttpOnly" in session and "SameSite=lax" in session
    csrf = next(c for c in cookies if c.startswith("docuscan_csrf="))
    assert "HttpOnly" not in csrf


def test_csrf_token_required_on_unsafe_methods(app, make_client):
    c = make_client("d@example.org")
    c.csrf = None
    r = c.post("/api/v1/auth/logout")  # logout est tolérant ; on teste une route authentifiée
    c2 = make_client("e@example.org")
    c2.csrf = None
    assert c2.patch("/api/v1/documents/00000000-0000-0000-0000-000000000000", json={}).status_code == 403
    assert r.status_code == 200


def test_foreign_origin_rejected(app, make_client):
    c = make_client("f@example.org")
    r = c.post("/api/v1/auth/logout", headers={"Origin": "https://evil.example"})
    assert r.status_code == 403 and r.json()["error"]["code"] == "ORIGIN_NOT_ALLOWED"


def test_register_and_weak_password(app):
    anon = Client(app)
    weak = anon.post("/api/v1/auth/register", json={"email": "n@example.org", "password": "short"})
    assert weak.status_code == 422 and weak.json()["error"]["code"] == "WEAK_PASSWORD"
    ok = anon.post("/api/v1/auth/register", json={"email": "N@Example.org", "password": PASSWORD})
    assert ok.status_code == 201 and ok.json()["user"]["email"] == "n@example.org"
    dup = Client(app).post("/api/v1/auth/register", json={"email": "n@example.org", "password": PASSWORD})
    assert dup.status_code == 409


def test_registration_can_be_disabled(app, monkeypatch):
    from app.core.config import reset_settings_cache

    monkeypatch.setenv("ALLOW_REGISTRATION", "false")
    reset_settings_cache()
    r = Client(app).post("/api/v1/auth/register", json={"email": "z@example.org", "password": PASSWORD})
    assert r.status_code == 403


def test_login_rate_limit(app, make_client, monkeypatch):
    from app.core.config import reset_settings_cache

    make_client("g@example.org")
    monkeypatch.setenv("RATE_LIMIT_ENABLED", "true")
    monkeypatch.setenv("RATE_LOGIN", "3/60")
    reset_settings_cache()
    anon = Client(app)
    codes = [anon.login("g@example.org", "Mauvais-mot-de-passe-1").status_code for _ in range(5)]
    assert codes[:3] == [401, 401, 401] and codes[3] == 429
    assert anon.http.post("/api/v1/auth/login", json={"email": "x", "password": "y"}).headers["retry-after"]


def test_passwords_are_hashed_with_argon2id(app, make_client):
    from app.db.models import User
    from app.db.session import session_scope

    make_client("h@example.org")
    with session_scope() as db:
        h = db.query(User).filter_by(email="h@example.org").one().password_hash
    assert h.startswith("$argon2id$") and PASSWORD not in h


def test_session_expiry(app, make_client):
    from datetime import UTC, datetime, timedelta

    from app.db.models import AuthSession
    from app.db.session import session_scope

    c = make_client("i@example.org")
    with session_scope() as db:
        db.query(AuthSession).update({"expires_at": datetime.now(UTC) - timedelta(minutes=1)})
    r = c.get("/api/v1/documents")
    assert r.status_code == 401 and r.json()["error"]["code"] == "SESSION_EXPIRED"


def test_error_messages_follow_accept_language(app, make_client):
    fr = Client(app, "fr-FR,fr;q=0.9").login("nobody@example.org")
    en = Client(app, "en-US,en;q=0.8").login("nobody@example.org")
    assert fr.json()["error"]["message"] == "Identifiants incorrects."
    assert en.json()["error"]["message"] == "Incorrect credentials."
