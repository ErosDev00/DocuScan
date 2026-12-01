"""Import, validation, permissions, suppression (scénarios T-001 à T-008 de l'annexe B)."""

import pymupdf
import pytest

from app.db.models import Document, PageText, ProcessingJob
from app.db.session import session_scope
from app.documents.storage import LocalStorage

API = "/api/v1"


def doc_pages(client, doc_id):
    return client.get(f"{API}/documents/{doc_id}/pages").json()


def test_t001_native_pdf_text_extracted_without_ocr(alice, samples):
    r = alice.upload(samples["text_pdf"])
    assert r.status_code == 201
    body = r.json()
    assert body["status"] == "pending"  # le statut « en attente » est renvoyé à l'import
    assert "storage_key" not in body and "path" not in body
    doc = alice.get(f"{API}/documents/{body['id']}").json()
    assert doc["status"] == "completed" and doc["page_count"] == 5
    pages = doc_pages(alice, body["id"])
    assert [p["method"] for p in pages] == ["native"] * 5  # OCR-01 : pas d'OCR inutile
    hits = alice.get(f"{API}/search", params={"q": "énergie cinétique"}).json()
    assert hits["total"] >= 1 and any(h["page_number"] == 3 for h in hits["items"])


def test_t002_scanned_pdf_goes_through_ocr_page_by_page(alice, samples):
    r = alice.upload(samples["scan_pdf"], language="fra")
    doc = alice.get(f"{API}/documents/{r.json()['id']}").json()
    assert doc["status"] == "completed" and doc["page_count"] == 4
    pages = doc_pages(alice, doc["id"])
    assert [p["page_number"] for p in pages] == [1, 2, 3, 4]
    assert all(p["method"] == "ocr" and p["ocr_confidence"] is not None for p in pages)
    page4 = alice.get(f"{API}/documents/{doc['id']}/pages/4").json()
    assert "frottement" in page4["text"].lower()  # OCR-05 : texte rattaché à la bonne page
    assert page4["page_count"] == 4


@pytest.mark.parametrize("key,lang,expected", [("png", "fra", "dossier"), ("jpg", "eng", "budget")])
def test_images_are_recognised(alice, samples, key, lang, expected):
    r = alice.upload(samples[key], language=lang)
    doc = alice.get(f"{API}/documents/{r.json()['id']}").json()
    assert doc["status"] == "completed" and doc["page_count"] == 1
    assert expected in alice.get(f"{API}/documents/{doc['id']}/pages/1").json()["text"].lower()


def test_rotated_image_is_straightened(alice, samples, monkeypatch):
    from app.core.config import reset_settings_cache

    monkeypatch.setenv("OCR_AUTO_ROTATE", "true")
    reset_settings_cache()
    r = alice.upload(samples["rotated_png"], language="fra")
    text = alice.get(f"{API}/documents/{r.json()['id']}/pages/1").json()["text"].lower()
    assert "archives" in text and "dossier" in text


def test_t003_wrong_content_with_pdf_extension_is_refused(alice):
    r = alice.upload(None, filename="faux.pdf", content=b"MZ\x90\x00 ceci n'est pas un pdf" * 20)
    assert r.status_code == 415
    assert r.json()["error"]["code"] in ("UNSUPPORTED_FILE_TYPE", "FILE_TYPE_MISMATCH")
    with session_scope() as db:
        assert db.query(Document).count() == 0 and db.query(ProcessingJob).count() == 0  # aucun traitement lancé


def test_png_renamed_to_pdf_is_a_mismatch(alice, samples):
    r = alice.upload(samples["png"], filename="photo.pdf")
    assert r.status_code == 415 and r.json()["error"]["code"] == "FILE_TYPE_MISMATCH"


def test_forbidden_extension_and_empty_file(alice):
    r = alice.upload(None, filename="virus.exe", content=b"MZ" * 100)
    assert r.status_code == 415 and r.json()["error"]["code"] == "UNSUPPORTED_FILE_TYPE"
    r2 = alice.upload(None, filename="vide.pdf", content=b"")
    assert r2.status_code == 422 and r2.json()["error"]["code"] == "EMPTY_FILE"


def test_file_too_large_is_refused_with_explanation(alice, samples, monkeypatch):
    from app.core.config import reset_settings_cache

    monkeypatch.setenv("MAX_UPLOAD_MB", "1")
    reset_settings_cache()
    big = b"%PDF-1.4\n" + b"0" * (2 * 1024 * 1024)
    r = alice.upload(None, filename="gros.pdf", content=big)
    assert r.status_code == 413
    assert r.json()["error"]["code"] == "FILE_TOO_LARGE" and "1 Mo" in r.json()["error"]["message"]


def test_encrypted_pdf_is_refused(alice, tmp_path):
    src = tmp_path / "secret.pdf"
    d = pymupdf.open()
    d.new_page().insert_text((72, 72), "confidentiel")
    d.save(src, encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw="mdp", owner_pw="mdp")
    r = alice.upload(src)
    assert r.status_code == 422 and r.json()["error"]["code"] == "PDF_ENCRYPTED"


def test_page_limit_enforced(alice, samples, monkeypatch):
    from app.core.config import reset_settings_cache

    monkeypatch.setenv("MAX_PAGES", "2")
    reset_settings_cache()
    r = alice.upload(samples["text_pdf"])
    assert r.status_code == 422 and r.json()["error"]["code"] == "TOO_MANY_PAGES"


def test_quota_enforced(alice, samples, monkeypatch):
    from app.core.config import reset_settings_cache

    monkeypatch.setenv("USER_QUOTA_MB", "1")
    reset_settings_cache()
    assert alice.upload(samples["text_pdf"]).status_code == 201
    big = b"%PDF-1.4\n" + b"1" * (1100 * 1024)
    r = alice.upload(None, filename="x.pdf", content=big)
    assert r.status_code == 413 and r.json()["error"]["code"] == "QUOTA_EXCEEDED"


def test_unknown_or_disallowed_ocr_language(alice, samples):
    r = alice.upload(samples["text_pdf"], language="deu")
    assert r.status_code == 422 and r.json()["error"]["code"] == "LANGUAGE_NOT_ALLOWED"
    assert alice.upload(samples["text_pdf"], language="fra+eng").status_code == 201


def test_filename_is_sanitised_and_storage_name_is_random(alice, samples):
    r = alice.upload(samples["text_pdf"], filename="../../etc/passwd\x00<script>.pdf")
    assert r.status_code == 201
    name = r.json()["filename"]
    assert "/" not in name and "\x00" not in name and not name.startswith("..")
    with session_scope() as db:
        key = db.query(Document).one().storage_key
    path = LocalStorage().path_for(key)
    assert path.is_file() and "passwd" not in str(path) and "script" not in str(path)


def test_t005_user_cannot_access_another_users_document(alice, bob, samples):
    doc_id = alice.upload(samples["text_pdf"]).json()["id"]
    for method, url in [("get", ""), ("get", "/status"), ("get", "/pages"), ("get", "/pages/1"),
                        ("get", "/file"), ("post", "/reprocess"), ("delete", ""), ("patch", "")]:
        kw = {"json": {"folder": "x"}} if method == "patch" else {}
        r = getattr(bob, method)(f"{API}/documents/{doc_id}{url}", **kw)
        assert r.status_code == 404, (method, url, r.status_code)  # ressource « non visible »
        assert "frottement" not in r.text and "Chapitre" not in r.text
    assert bob.get(f"{API}/documents").json()["total"] == 0
    assert alice.get(f"{API}/documents/{doc_id}").status_code == 200  # intact chez le propriétaire


def test_t006_corrupted_pdf_fails_with_clear_message_and_worker_continues(alice, samples):
    r = alice.upload(samples["corrupt_pdf"])
    assert r.status_code == 201
    doc = alice.get(f"{API}/documents/{r.json()['id']}").json()
    assert doc["status"] == "failed" and doc["error"]["code"] == "PDF_CORRUPTED"
    assert "endommagé" in doc["error"]["message"]
    st = alice.get(f"{API}/documents/{doc['id']}/status").json()
    assert st["status"] == "failed" and st["error"]["code"] == "PDF_CORRUPTED" and st["attempts"] == 1
    # Les autres tâches ne sont pas bloquées :
    ok = alice.upload(samples["text_pdf"]).json()["id"]
    assert alice.get(f"{API}/documents/{ok}").json()["status"] == "completed"


def test_error_message_is_translated(make_client, samples):
    en = make_client("en@example.org", lang="en")
    doc = en.upload(samples["corrupt_pdf"]).json()
    msg = en.get(f"{API}/documents/{doc['id']}").json()["error"]["message"]
    assert "damaged" in msg


def test_reprocess_failed_document_without_duplicating_pages(alice, samples):
    doc_id = alice.upload(samples["text_pdf"]).json()["id"]
    n_before = len(doc_pages(alice, doc_id))
    r = alice.post(f"{API}/documents/{doc_id}/reprocess", json={"force_ocr": False})
    assert r.status_code == 202
    assert len(doc_pages(alice, doc_id)) == n_before == 5  # DOC-05 : pas de doublon
    with session_scope() as db:
        assert db.query(ProcessingJob).filter_by(document_id=doc_id).count() == 2  # nouvelle tâche créée
        assert db.query(PageText).filter_by(document_id=doc_id).count() == 5


def test_reprocess_with_force_ocr_uses_ocr_on_native_pdf(alice, samples):
    doc_id = alice.upload(samples["text_pdf"], language="fra").json()["id"]
    alice.post(f"{API}/documents/{doc_id}/reprocess", json={"force_ocr": True})
    methods = {p["method"] for p in doc_pages(alice, doc_id)}
    assert methods <= {"ocr", "native"} and "ocr" in methods


def test_only_one_active_job_per_document(alice, samples):
    doc_id = alice.upload(samples["text_pdf"]).json()["id"]
    with session_scope() as db:
        db.add(ProcessingJob(document_id=doc_id, status="queued"))
    r = alice.post(f"{API}/documents/{doc_id}/reprocess", json={})
    assert r.status_code == 409 and r.json()["error"]["code"] == "JOB_ALREADY_ACTIVE"


def test_t007_delete_removes_access_index_and_file(alice, samples):
    doc_id = alice.upload(samples["text_pdf"]).json()["id"]
    assert alice.get(f"{API}/search", params={"q": "frottement"}).json()["total"] >= 1
    with session_scope() as db:
        key = db.query(Document).one().storage_key
    path = LocalStorage().path_for(key)
    assert path.is_file()
    assert alice.delete(f"{API}/documents/{doc_id}").status_code == 204
    assert alice.get(f"{API}/documents/{doc_id}").status_code == 404
    assert alice.get(f"{API}/documents/{doc_id}/file").status_code == 404
    assert alice.get(f"{API}/search", params={"q": "frottement"}).json()["total"] == 0
    assert not path.exists()
    with session_scope() as db:
        assert db.query(PageText).count() == 0 and db.query(ProcessingJob).count() == 0


def test_t008_duplicate_policy_is_defined_and_per_user(alice, bob, samples):
    assert alice.upload(samples["text_pdf"]).status_code == 201
    dup = alice.upload(samples["text_pdf"], filename="copie.pdf")
    assert dup.status_code == 409 and dup.json()["error"]["code"] == "DUPLICATE_DOCUMENT"
    assert bob.upload(samples["text_pdf"]).status_code == 201  # détection limitée à l'espace de l'utilisateur
    assert alice.get(f"{API}/documents").json()["total"] == 1


def test_file_download_headers_and_content(alice, samples):
    doc_id = alice.upload(samples["text_pdf"]).json()["id"]
    inline = alice.get(f"{API}/documents/{doc_id}/file")
    assert inline.status_code == 200 and inline.headers["content-type"] == "application/pdf"
    assert inline.content == samples["text_pdf"].read_bytes()
    assert inline.headers["x-content-type-options"] == "nosniff"
    assert inline.headers["content-disposition"].startswith("inline")
    dl = alice.get(f"{API}/documents/{doc_id}/file", params={"download": "true"})
    assert dl.headers["content-disposition"].startswith("attachment")


def test_library_filters_sorting_and_pagination(alice, samples):
    a = alice.upload(samples["text_pdf"], folder="Cours").json()["id"]
    alice.upload(samples["corrupt_pdf"])
    alice.upload(samples["png"], language="fra", folder="Courriers")
    lst = alice.get(f"{API}/documents").json()
    assert lst["total"] == 3 and lst["pages"] == 1
    assert alice.get(f"{API}/documents", params={"status": "failed"}).json()["total"] == 1
    assert alice.get(f"{API}/documents", params={"type": "image"}).json()["total"] == 1
    assert alice.get(f"{API}/documents", params={"folder": "Cours"}).json()["items"][0]["id"] == a
    assert alice.get(f"{API}/documents", params={"q": "cours"}).json()["total"] == 1
    assert alice.get(f"{API}/documents", params={"q": "%"}).json()["total"] == 0  # joker échappé
    paged = alice.get(f"{API}/documents", params={"size": 2, "page": 2}).json()
    assert len(paged["items"]) == 1 and paged["pages"] == 2
    names = [d["filename"] for d in alice.get(f"{API}/documents", params={"sort": "name_asc"}).json()["items"]]
    assert names == sorted(names, key=str.lower)
    assert alice.get(f"{API}/documents", params={"sort": "evil; DROP TABLE users"}).status_code == 422


def test_folders_and_patch(alice, samples):
    doc_id = alice.upload(samples["text_pdf"]).json()["id"]
    r = alice.patch(f"{API}/documents/{doc_id}", json={"folder": "  Physique   L1 "})
    assert r.json()["folder"] == "Physique L1"
    assert alice.get(f"{API}/folders").json() == [{"name": "Physique L1", "count": 1}]
    assert alice.patch(f"{API}/documents/{doc_id}", json={"folder": None}).json()["folder"] is None


def test_stats_endpoint(alice, samples):
    alice.upload(samples["text_pdf"])
    alice.upload(samples["corrupt_pdf"])
    s = alice.get(f"{API}/stats").json()
    assert s["documents"]["total"] == 2 and s["documents"]["failed"] == 1 and s["pages_indexed"] == 5
    assert s["recent_failures"][0]["error"]["code"] == "PDF_CORRUPTED"
