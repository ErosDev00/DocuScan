"""Robustesse du pipeline : tentatives limitées, erreurs partielles, reprise après redémarrage (T-010)."""

from datetime import UTC, datetime, timedelta

import pytest

from app.db.models import Document, PageText, ProcessingJob
from app.db.session import session_scope
from app.ocr import engine, pipeline
from app.workers.recovery import recover_stale_jobs

API = "/api/v1"


def job_of(doc_id):
    with session_scope() as db:
        return db.query(ProcessingJob).filter_by(document_id=doc_id).order_by(ProcessingJob.id.desc()).first()


def test_transient_error_is_retried_then_succeeds(alice, samples, monkeypatch):
    original = pipeline._process_image
    calls = {"n": 0}

    def flaky(*a, **k):
        calls["n"] += 1
        if calls["n"] == 1:
            raise ConnectionError("réseau instable")
        return original(*a, **k)

    monkeypatch.setattr(pipeline, "_process_image", flaky)
    doc = alice.upload(samples["png"], language="fra").json()
    assert alice.get(f"{API}/documents/{doc['id']}").json()["status"] == "completed"
    assert job_of(doc["id"]).attempts == 2


def test_attempts_are_limited_and_failure_is_explicit(alice, samples, monkeypatch):
    monkeypatch.setattr(pipeline, "_process_image", lambda *a, **k: (_ for _ in ()).throw(OSError("disque")))
    doc = alice.upload(samples["png"], language="fra").json()
    final = alice.get(f"{API}/documents/{doc['id']}").json()
    assert final["status"] == "failed" and final["error"]["code"] == "UNEXPECTED_ERROR"
    j = job_of(doc["id"])
    assert j.attempts == 3 and j.status == "failed" and j.error_message == "OSError"  # ni message ni contenu


def test_permanent_errors_are_not_retried(alice, samples):
    doc = alice.upload(samples["corrupt_pdf"]).json()
    assert job_of(doc["id"]).attempts == 1


def test_missing_ocr_language_is_a_permanent_clear_error(alice, samples, monkeypatch):
    monkeypatch.setattr(engine, "installed_languages", lambda: frozenset({"eng"}))
    monkeypatch.setattr("app.documents.service.installed_languages", lambda: frozenset())  # contourne le contrôle à l'import
    doc = alice.upload(samples["png"], language="fra").json()
    final = alice.get(f"{API}/documents/{doc['id']}").json()
    assert final["status"] == "failed" and final["error"]["code"] == "OCR_LANGUAGE_UNAVAILABLE"
    assert job_of(doc["id"]).attempts == 1


def test_partial_ocr_failure_keeps_other_pages_with_warning(alice, samples, monkeypatch):
    real = engine.recognize
    seen = {"n": 0}

    def flaky(image, lang, **kw):
        seen["n"] += 1
        if seen["n"] == 2:
            raise RuntimeError("tesseract a planté")
        return real(image, lang, **kw)

    monkeypatch.setattr(engine, "recognize", flaky)
    doc = alice.upload(samples["scan_pdf"], language="fra").json()
    final = alice.get(f"{API}/documents/{doc['id']}").json()
    assert final["status"] == "completed" and final["warnings"] == 1  # OCR-04 / « erreur OCR partielle »
    pages = alice.get(f"{API}/documents/{doc['id']}/pages").json()
    assert pages[1]["warning"]["code"] == "OCR_PAGE_FAILED"
    assert "frottement" in alice.get(f"{API}/documents/{doc['id']}/pages/4").json()["text"].lower()


def test_all_pages_failing_marks_document_failed(alice, samples, monkeypatch):
    monkeypatch.setattr(engine, "recognize", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("x")))
    doc = alice.upload(samples["scan_pdf"], language="fra").json()
    final = alice.get(f"{API}/documents/{doc['id']}").json()
    assert final["status"] == "failed" and final["error"]["code"] == "OCR_FAILED"
    with session_scope() as db:
        assert db.query(PageText).filter_by(document_id=doc["id"]).count() == 0  # index jamais incohérent


def test_blank_page_is_flagged(alice, tmp_path):
    from PIL import Image

    p = tmp_path / "vide.png"
    Image.new("L", (900, 900), 255).save(p)
    doc = alice.upload(p, language="fra").json()
    page = alice.get(f"{API}/documents/{doc['id']}/pages/1").json()
    assert page["warning"]["code"] == "EMPTY_PAGE"


def test_integrity_check_detects_tampered_file(alice, samples):
    from app.documents.storage import LocalStorage

    doc = alice.upload(samples["text_pdf"]).json()
    with session_scope() as db:
        key = db.query(Document).one().storage_key
    LocalStorage().path_for(key).write_bytes(b"%PDF-1.4 altere")
    alice.post(f"{API}/documents/{doc['id']}/reprocess", json={})
    final = alice.get(f"{API}/documents/{doc['id']}").json()
    assert final["status"] == "failed" and final["error"]["code"] == "FILE_INTEGRITY"


def test_deleted_file_is_reported(alice, samples):
    from app.documents.storage import LocalStorage

    doc = alice.upload(samples["text_pdf"]).json()
    with session_scope() as db:
        key = db.query(Document).one().storage_key
    LocalStorage().path_for(key).unlink()
    alice.post(f"{API}/documents/{doc['id']}/reprocess", json={})
    assert alice.get(f"{API}/documents/{doc['id']}").json()["error"]["code"] == "FILE_MISSING"


def test_t010_interrupted_job_is_recovered_after_restart(alice, samples, monkeypatch):
    doc = alice.upload(samples["text_pdf"]).json()
    # Simule un worker tué en plein traitement : tâche « running », battement de cœur ancien.
    with session_scope() as db:
        j = db.query(ProcessingJob).one()
        j.status, j.heartbeat_at, j.attempts = "running", datetime.now(UTC) - timedelta(hours=1), 1
        d = db.get(Document, doc["id"])
        d.status = "processing"
        db.query(PageText).filter_by(document_id=doc["id"]).delete()
    with session_scope() as db:
        counts = recover_stale_jobs(db)  # exécuté au démarrage de l'API et du worker
    assert counts["requeued"] == 1
    final = alice.get(f"{API}/documents/{doc['id']}").json()
    assert final["status"] == "completed" and final["page_count"] == 5  # repris, sans corruption silencieuse


def test_t010_interrupted_job_beyond_attempts_fails_explicitly(alice, samples):
    doc = alice.upload(samples["text_pdf"]).json()
    with session_scope() as db:
        j = db.query(ProcessingJob).one()
        j.status, j.heartbeat_at, j.attempts = "running", datetime.now(UTC) - timedelta(hours=1), 3
        db.get(Document, doc["id"]).status = "processing"
    with session_scope() as db:
        assert recover_stale_jobs(db)["failed"] == 1
    final = alice.get(f"{API}/documents/{doc['id']}").json()
    assert final["status"] == "failed" and final["error"]["code"] == "WORKER_INTERRUPTED"
    assert "Relancez" in final["error"]["message"]


def test_recent_running_job_is_not_touched(alice, samples):
    doc = alice.upload(samples["text_pdf"]).json()
    with session_scope() as db:
        j = db.query(ProcessingJob).one()
        j.status, j.heartbeat_at = "running", datetime.now(UTC)
    with session_scope() as db:
        assert recover_stale_jobs(db) == {"requeued": 0, "failed": 0, "reenqueued_waiting": 0}
    assert doc["id"]


def test_duplicate_execution_is_idempotent(alice, samples):
    doc = alice.upload(samples["text_pdf"]).json()
    jid = job_of(doc["id"]).id
    pipeline.process_job(jid)  # déjà terminée : l'exécution en double est ignorée
    with session_scope() as db:
        assert db.query(PageText).filter_by(document_id=doc["id"]).count() == 5


def test_document_deleted_during_processing_is_handled(alice, samples, monkeypatch):
    real = pipeline._ensure_document_exists

    def gone(session, document_id):
        raise pipeline.DocumentGone()

    monkeypatch.setattr(pipeline, "_ensure_document_exists", gone)
    doc = alice.upload(samples["text_pdf"]).json()  # le traitement s'arrête sans erreur ni page orpheline
    monkeypatch.setattr(pipeline, "_ensure_document_exists", real)
    with session_scope() as db:
        assert db.query(PageText).filter_by(document_id=doc["id"]).count() == 0


@pytest.mark.parametrize("n", [1])
def test_temp_files_are_cleaned(alice, samples, tmp_path, n):
    from app.documents.storage import LocalStorage

    alice.upload(samples["scan_pdf"], language="fra")
    alice.upload(samples["corrupt_pdf"])
    assert list(LocalStorage().tmp_dir.iterdir()) == []  # aucun fichier temporaire résiduel
