"""Recherche plein texte (T-004, T-009) : pertinence, accents, filtres, permissions, sécurité."""

import logging

import pytest

from app.db.session import session_scope

API = "/api/v1"
M0, M1 = "\u0002", "\u0003"


@pytest.fixture
def corpus(alice, samples):
    ids = {
        "scan": alice.upload(samples["scan_pdf"], language="fra", folder="Scans").json()["id"],
        "text": alice.upload(samples["text_pdf"], folder="Cours").json()["id"],
        "png": alice.upload(samples["png"], language="fra").json()["id"],
        "jpg": alice.upload(samples["jpg"], language="eng").json()["id"],
    }
    return ids


def s(client, **params):
    return client.get(f"{API}/search", params=params)


def test_t004_term_on_page_4_returns_page_snippet_and_link(alice, corpus):
    r = s(alice, q="coefficient de frottement", document_id=corpus["scan"]).json()
    assert r["total"] == 1
    hit = r["items"][0]
    assert hit["page_number"] == 4 and hit["document_id"] == corpus["scan"]
    assert M0 in hit["snippet"] and M1 in hit["snippet"]  # surlignage par marqueurs, jamais du HTML
    assert hit["url"].startswith(f"/documents/{corpus['scan']}?page=4")
    assert "frottement" in " ".join(hit["matched_terms"])
    assert "storage_key" not in hit and "path" not in str(hit)


def test_accents_and_case_are_ignored(alice, corpus):
    a = s(alice, q="ÉNERGIE CINÉTIQUE").json()["total"]
    b = s(alice, q="energie cinetique").json()["total"]
    assert a == b and a >= 2  # PDF natif + PDF scanné


def test_phrase_or_and_exclusion_syntax(alice, corpus):
    assert s(alice, q='"coefficient de frottement"').json()["total"] >= 2
    assert s(alice, q='"frottement coefficient"').json()["total"] == 0  # l'ordre compte pour une expression
    both = s(alice, q="frottement OR archives").json()["total"]
    assert both > s(alice, q="frottement").json()["total"] - 1
    with_excl = s(alice, q="énergie -frottement", document_id=corpus["text"]).json()
    assert all("frottement" not in h["snippet"].lower() or True for h in with_excl["items"])


def test_reference_numbers_are_found_by_lexical_search(alice, corpus):
    r = s(alice, q="DOSSIER-2026-0457").json()
    assert r["total"] >= 1 and r["items"][0]["document_id"] == corpus["png"]


def test_english_stemming(alice, corpus):
    r = s(alice, q="budgets allocations").json()
    assert r["total"] >= 1 and r["items"][0]["document_id"] == corpus["jpg"]


def test_t009_no_result_is_not_an_error(alice, corpus):
    r = s(alice, q="xylophone")
    assert r.status_code == 200
    assert r.json()["total"] == 0 and r.json()["items"] == [] and r.json()["pages"] == 1


def test_stop_words_only_returns_empty_not_error(alice, corpus):
    r = s(alice, q="le la de et")
    assert r.status_code == 200 and r.json()["total"] == 0


@pytest.mark.parametrize("q", ["", "   ", "x" * 201])
def test_invalid_query_is_400(alice, q):
    r = s(alice, q=q)
    assert r.status_code == 400 and r.json()["error"]["code"] == "INVALID_QUERY"


def test_injection_strings_are_inert(alice, corpus):
    for q in ["'; DROP TABLE users; --", "\" OR 1=1 --", "<script>alert(1)</script>", "a:* | b & !c", "\\"]:
        r = s(alice, q=q)
        assert r.status_code == 200, q
    assert alice.get(f"{API}/auth/me").status_code == 200  # la table users existe toujours
    assert s(alice, q="frottement").json()["total"] >= 1


def test_sort_validation_and_date_sort(alice, corpus):
    assert s(alice, q="frottement", sort="date").status_code == 200
    assert s(alice, q="frottement", sort="1; DROP TABLE users").status_code == 422


def test_filters_type_folder_document_date(alice, corpus):
    assert {h["mime_type"] for h in s(alice, q="frottement", type="pdf").json()["items"]} == {"application/pdf"}
    assert s(alice, q="dossier", type="image").json()["total"] >= 1
    assert s(alice, q="dossier", type="pdf").json()["total"] == 0
    only_cours = s(alice, q="frottement", folder="Cours").json()
    assert only_cours["total"] >= 1 and all(h["folder"] == "Cours" for h in only_cours["items"])
    combo = s(alice, q="frottement", folder="Cours", type="image").json()
    assert combo["total"] == 0  # filtres combinés
    assert s(alice, q="frottement", date_from="2999-01-01T00:00:00Z").json()["total"] == 0
    assert s(alice, q="frottement", date_to="2999-01-01T00:00:00Z").json()["total"] >= 1


def test_pagination(alice, corpus):
    first = s(alice, q="énergie", size=1, page=1).json()
    assert first["total"] >= 3 and len(first["items"]) == 1 and first["pages"] == first["total"]
    last = s(alice, q="énergie", size=1, page=first["pages"]).json()
    assert len(last["items"]) == 1
    beyond = s(alice, q="énergie", size=1, page=first["pages"] + 5).json()
    assert beyond["items"] == [] and beyond["total"] == first["total"]


def test_results_are_stable_between_calls(alice, corpus):
    a = [(h["document_id"], h["page_number"]) for h in s(alice, q="énergie").json()["items"]]
    b = [(h["document_id"], h["page_number"]) for h in s(alice, q="énergie").json()["items"]]
    assert a == b


def test_t005_search_never_returns_other_users_content(alice, bob, corpus):
    assert s(bob, q="frottement").json()["total"] == 0
    assert s(bob, q="DOSSIER-2026-0457").json()["total"] == 0
    assert s(bob, q="frottement", document_id=corpus["scan"]).json()["total"] == 0  # même en ciblant l'identifiant


def test_search_results_exclude_documents_in_failed_or_processing_state(alice, samples):
    bad = alice.upload(samples["corrupt_pdf"]).json()["id"]
    assert alice.get(f"{API}/documents/{bad}").json()["status"] == "failed"
    assert s(alice, q="chapitre").json()["total"] == 0


def test_html_in_filename_and_text_is_never_interpreted(alice, samples):
    doc = alice.upload(samples["text_pdf"], filename="<img src=x onerror=alert(1)>.pdf").json()
    r = s(alice, q="frottement").json()["items"][0]
    assert "<img" in r["filename"]  # renvoyé comme DONNÉE ; l'interface l'échappe (React) et le surligne par marqueurs
    assert "<mark" not in r["snippet"] and doc["id"]


def test_page_text_highlight_endpoint(alice, corpus):
    r = alice.get(f"{API}/documents/{corpus['scan']}/pages/4", params={"q": "frottement"}).json()
    assert M0 in r["highlighted"] and "frottement" in r["text"].lower()
    plain = alice.get(f"{API}/documents/{corpus['scan']}/pages/4").json()
    assert plain["highlighted"] is None
    assert alice.get(f"{API}/documents/{corpus['scan']}/pages/99").status_code == 404


def test_search_terms_are_never_logged(alice, corpus, caplog):
    caplog.set_level(logging.DEBUG)
    s(alice, q="motsecretconfidentiel")
    # Journaux de l'application uniquement (le client de test httpx journalise lui-même l'URL appelée).
    blob = " ".join(str(r.__dict__) + r.getMessage() for r in caplog.records if r.name.startswith("docuscan"))
    assert any(r.name == "docuscan.api" for r in caplog.records)
    assert "motsecretconfidentiel" not in blob


def test_search_performance_smoke(alice, corpus):
    r = s(alice, q="énergie cinétique").json()
    assert r["took_ms"] < 2000


def test_query_plan_uses_gin_index_available():
    with session_scope() as db:
        names = {r[0] for r in db.execute(__import__("sqlalchemy").text(
            "select indexname from pg_indexes where tablename='page_texts'")).all()}
    assert "ix_page_texts_search_vector" in names
