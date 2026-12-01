"""Fixtures de test : vrai PostgreSQL (migrations Alembic appliquées), stockage temporaire, OCR réel."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

TEST_DB = os.environ.get("TEST_DATABASE_URL", "postgresql+psycopg://docuscan:docuscan@localhost:5432/docuscan_test")
os.environ["DATABASE_URL"] = TEST_DB
os.environ["ENV"] = "test"
os.environ["QUEUE_MODE"] = "sync"
os.environ["RATE_LIMIT_ENABLED"] = "false"
os.environ["RETRY_BACKOFF"] = "0,0"
os.environ["OCR_DPI"] = "150"  # 150 dpi suffit aux documents de test et accélère l'OCR
os.environ["OCR_AUTO_ROTATE"] = "false"  # activé explicitement dans le test de rotation
os.environ["SECRET_KEY"] = "test-secret-key-test-secret-key-0123456789"

from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app.core.config import get_settings, reset_settings_cache  # noqa: E402
from app.core.ratelimit import reset_rate_limits  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.db.models import User  # noqa: E402
from app.db.session import dispose_engine, get_engine, session_scope  # noqa: E402

PASSWORD = "Test-Passw0rd-123"


@pytest.fixture(scope="session", autouse=True)
def _migrate_database(tmp_path_factory):
    """Applique les migrations Alembic sur une base vierge (les migrations sont donc testées)."""
    backend_dir = Path(__file__).resolve().parents[1]
    engine = get_engine()
    with engine.begin() as conn:
        conn.execute(text("DROP SCHEMA public CASCADE"))
        conn.execute(text("CREATE SCHEMA public"))
        conn.execute(text("DROP TEXT SEARCH CONFIGURATION IF EXISTS docuscan_fr"))
        conn.execute(text("DROP TEXT SEARCH CONFIGURATION IF EXISTS docuscan_en"))
    result = subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], cwd=backend_dir,
                            capture_output=True, text=True, env=os.environ.copy())
    assert result.returncode == 0, result.stderr
    yield
    dispose_engine()


@pytest.fixture(autouse=True)
def _clean(tmp_path, monkeypatch):
    monkeypatch.setenv("STORAGE_DIR", str(tmp_path / "storage"))
    monkeypatch.setenv("RATE_LIMIT_ENABLED", "false")
    reset_settings_cache()
    reset_rate_limits()
    engine = get_engine()
    with engine.begin() as conn:
        conn.execute(text("TRUNCATE users, sessions, documents, page_texts, processing_jobs, audit_events, "
                          "app_settings RESTART IDENTITY CASCADE"))
    yield
    reset_settings_cache()


@pytest.fixture
def settings():
    return get_settings()


def _make_user(email: str, role: str = "user", active: bool = True) -> int:
    with session_scope() as db:
        user = User(email=email, password_hash=hash_password(PASSWORD), role=role, is_active=active)
        db.add(user)
        db.flush()
        return user.id


class Client:
    """Client de test avec gestion de la session (cookie) et du jeton CSRF."""

    def __init__(self, app, lang: str = "fr"):
        self.http = TestClient(app, base_url="http://testserver", headers={"Accept-Language": lang})
        self.csrf: str | None = None

    def login(self, email: str, password: str = PASSWORD):
        r = self.http.post("/api/v1/auth/login", json={"email": email, "password": password})
        if r.status_code == 200:
            self.csrf = r.json()["csrf_token"]
        return r

    def request(self, method: str, url: str, **kw):
        headers = kw.pop("headers", {})
        if self.csrf and method.upper() not in ("GET", "HEAD"):
            headers["X-CSRF-Token"] = self.csrf
        return self.http.request(method, url, headers=headers, **kw)

    def get(self, url, **kw):
        return self.request("GET", url, **kw)

    def post(self, url, **kw):
        return self.request("POST", url, **kw)

    def patch(self, url, **kw):
        return self.request("PATCH", url, **kw)

    def delete(self, url, **kw):
        return self.request("DELETE", url, **kw)

    def upload(self, path: Path, *, language: str | None = None, folder: str | None = None,
               filename: str | None = None, content: bytes | None = None):
        data = {}
        if language:
            data["language"] = language
        if folder:
            data["folder"] = folder
        body = content if content is not None else path.read_bytes()
        return self.post("/api/v1/documents", files={"file": (filename or path.name, body)}, data=data)


@pytest.fixture
def app():
    from app.main import create_app

    return create_app()


@pytest.fixture
def make_client(app):
    def _factory(email: str, role: str = "user", lang: str = "fr", active: bool = True) -> Client:
        _make_user(email, role, active)
        c = Client(app, lang)
        if active:
            assert c.login(email).status_code == 200
        return c

    return _factory


@pytest.fixture
def alice(make_client):
    return make_client("alice@example.org")


@pytest.fixture
def bob(make_client):
    return make_client("bob@example.org")


@pytest.fixture
def admin(make_client):
    return make_client("admin@example.org", role="admin")


@pytest.fixture(scope="session")
def samples(tmp_path_factory) -> dict[str, Path]:
    from app.devtools import samples as s

    d = tmp_path_factory.mktemp("samples")
    return {
        "text_pdf": s.make_text_pdf(d / "cours-texte.pdf", s.COURS_PHYSIQUE),
        "scan_pdf": s.make_scanned_pdf(
            d / "cours-scan.pdf",
            ["Page de garde du cours", "Sommaire", s.COURS_PHYSIQUE[2], s.COURS_PHYSIQUE[3]],
            size=(1240, 1754), font_size=28,
        ),
        "png": s.make_image(d / "courrier.png", s.COURRIER_FR[0], size=(1240, 1754), font_size=30),
        "jpg": s.make_image(d / "report.jpg", s.REPORT_EN[0], size=(1240, 1754), font_size=30),
        "corrupt_pdf": s.make_corrupted_pdf(d / "corrompu.pdf", d / "cours-texte.pdf"),
        "rotated_png": s.make_image(d / "tourne.png", s.COURRIER_FR[0], size=(1240, 1754), font_size=30, rotate=90),
    }
