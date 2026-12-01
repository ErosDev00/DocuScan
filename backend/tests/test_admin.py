"""Administration, audit, paramètres, confidentialité des journaux."""

from app.db.models import AuditEvent
from app.db.session import session_scope

API = "/api/v1"


def test_admin_routes_are_forbidden_to_regular_users(alice):
    for url in ("/admin/stats", "/admin/users", "/admin/settings", "/admin/audit"):
        r = alice.get(f"{API}{url}")
        assert r.status_code == 403 and r.json()["error"]["code"] == "FORBIDDEN"


def test_admin_stats_expose_no_filenames_or_content(admin, alice, samples):
    alice.upload(samples["text_pdf"], filename="secret-rh-salaires.pdf")
    alice.upload(samples["corrupt_pdf"], filename="confidentiel.pdf")
    st = admin.get(f"{API}/admin/stats").json()
    assert st["documents"]["total"] == 2 and st["documents"]["failed"] == 1
    assert st["jobs_last_7_days"]["failures_by_code"] == {"PDF_CORRUPTED": 1}
    blob = str(st) + str(admin.get(f"{API}/admin/users").json())
    assert "secret-rh" not in blob and "confidentiel.pdf" not in blob and "Chapitre" not in blob


def test_admin_cannot_read_users_documents(admin, alice, samples):
    doc_id = alice.upload(samples["text_pdf"]).json()["id"]
    assert admin.get(f"{API}/documents/{doc_id}").status_code == 404
    assert admin.get(f"{API}/search", params={"q": "frottement"}).json()["total"] == 0


def test_deactivating_an_account_revokes_open_sessions(admin, alice):
    uid = alice.get(f"{API}/auth/me").json()["user"]["id"]
    r = admin.patch(f"{API}/admin/users/{uid}", json={"is_active": False})
    assert r.status_code == 200 and r.json()["is_active"] is False
    assert alice.get(f"{API}/documents").status_code == 401  # AUTH-04
    assert alice.login("alice@example.org").status_code == 401
    admin.patch(f"{API}/admin/users/{uid}", json={"is_active": True})
    assert alice.login("alice@example.org").status_code == 200


def test_cannot_demote_or_disable_self_or_last_admin(admin, make_client):
    me = admin.get(f"{API}/auth/me").json()["user"]["id"]
    assert admin.patch(f"{API}/admin/users/{me}", json={"is_active": False}).status_code == 409
    other = make_client("admin2@example.org", role="admin")
    oid = other.get(f"{API}/auth/me").json()["user"]["id"]
    assert other.patch(f"{API}/admin/users/{me}", json={"role": "user"}).status_code == 200
    r = admin.patch(f"{API}/admin/users/{oid}", json={"role": "user"})  # admin n'est plus admin
    assert r.status_code == 401 or r.status_code == 403
    r2 = other.patch(f"{API}/admin/users/{oid}", json={"is_active": False})
    assert r2.json()["error"]["code"] == "SELF_ACTION"


def test_last_active_admin_is_protected(admin, make_client):
    victim = make_client("only@example.org", role="admin")
    vid = victim.get(f"{API}/auth/me").json()["user"]["id"]
    victim.patch(f"{API}/admin/users/{admin.get(f'{API}/auth/me').json()['user']['id']}", json={"role": "user"})
    r = victim.patch(f"{API}/admin/users/{vid}", json={"role": "user"})
    assert r.json()["error"]["code"] == "SELF_ACTION"


def test_settings_roundtrip_and_effect(admin, alice, samples):
    r = admin.patch(f"{API}/admin/settings", json={"max_upload_mb": 1, "retention_days": 30})
    assert r.status_code == 200 and r.json()["max_upload_mb"] == 1
    big = b"%PDF-1.4\n" + b"0" * (2 * 1024 * 1024)
    assert alice.upload(None, filename="g.pdf", content=big).status_code == 413  # la nouvelle limite s'applique
    assert alice.get(f"{API}/config").json()["max_upload_mb"] == 1
    assert admin.patch(f"{API}/admin/settings", json={"max_upload_mb": 0}).status_code == 422
    assert admin.patch(f"{API}/admin/settings", json={"ocr_languages": ["klingon"]}).status_code == 422
    assert admin.patch(f"{API}/admin/settings", json={"ocr_languages": ["eng"]}).status_code == 422  # défaut fra exclu
    ok = admin.patch(f"{API}/admin/settings", json={"ocr_languages": ["eng"], "default_ocr_language": "eng"})
    assert ok.status_code == 200
    assert alice.upload(samples["text_pdf"], language="fra").json()["error"]["code"] == "LANGUAGE_NOT_ALLOWED"


def test_per_user_quota_override(admin, alice, samples):
    uid = alice.get(f"{API}/auth/me").json()["user"]["id"]
    assert admin.patch(f"{API}/admin/users/{uid}", json={"quota_mb": 1}).json()["quota_mb"] == 1
    assert alice.upload(samples["text_pdf"]).status_code == 201
    big = b"%PDF-1.4\n" + b"2" * (1100 * 1024)
    assert alice.upload(None, filename="q.pdf", content=big).status_code == 413
    admin.patch(f"{API}/admin/users/{uid}", json={"clear_quota": True})
    assert alice.upload(None, filename="q2.pdf", content=big).status_code == 201


def test_audit_trail_records_key_events_without_sensitive_content(admin, alice, samples):
    doc_id = alice.upload(samples["text_pdf"]).json()["id"]
    alice.post(f"{API}/documents/{doc_id}/reprocess", json={})
    alice.delete(f"{API}/documents/{doc_id}")
    alice.post(f"{API}/auth/logout")
    types = {e["event_type"] for e in admin.get(f"{API}/admin/audit", params={"size": 100}).json()["items"]}
    assert {"auth.login", "document.uploaded", "document.processed", "document.reprocess_requested",
            "document.deleted", "auth.logout"} <= types
    with session_scope() as db:
        blob = " ".join(str(e.meta) for e in db.query(AuditEvent).all())
    assert "Chapitre" not in blob and "frottement" not in blob and "Passw0rd" not in blob
    flt = admin.get(f"{API}/admin/audit", params={"event_type": "document.deleted"}).json()
    assert flt["total"] == 1 and flt["items"][0]["actor"] == "alice@example.org"


def test_failed_logins_are_audited_without_email_in_clear(app, admin):
    from tests.conftest import Client

    Client(app).login("inconnu@example.org", "Mauvais-mot-de-passe-1")
    items = admin.get(f"{API}/admin/audit", params={"event_type": "auth.login_failed"}).json()["items"]
    assert len(items) == 1 and "inconnu@example.org" not in str(items[0])


def test_health_endpoint_is_minimal(app):
    from tests.conftest import Client

    r = Client(app).get(f"{API}/health")
    assert r.status_code == 200 and r.json()["status"] == "ok"
    body = str(r.json()).lower()
    assert "password" not in body and "secret" not in body and "postgresql" not in body
    assert r.json()["checks"]["database"] == "ok" and r.json()["checks"]["ocr_engine"] == "ok"


def test_unknown_api_route_and_correlation_id(app):
    from tests.conftest import Client

    r = Client(app).get(f"{API}/inexistant")
    assert r.status_code == 404 and r.json()["error"]["correlation_id"]
    assert r.headers["x-request-id"] == r.json()["error"]["correlation_id"]


def test_unhandled_error_does_not_leak_details(app, alice, monkeypatch):
    from fastapi.testclient import TestClient

    import app.api.v1.meta as meta

    def boom(*a, **k):
        raise RuntimeError("mot de passe base = hunter2")

    monkeypatch.setattr(meta, "load_runtime_settings", boom)
    client = TestClient(app, raise_server_exceptions=False)
    r = client.get(f"{API}/config")
    assert r.status_code == 500 and "hunter2" not in r.text and r.json()["error"]["correlation_id"]
