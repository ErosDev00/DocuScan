import pytest

from app.core.i18n import MESSAGES, parse_accept_language, translate
from app.core.security import hash_token, password_is_strong
from app.documents import validation as v
from app.documents.storage import LocalStorage
from app.ocr.text import normalize_text


def test_normalize_text_strips_dangerous_control_characters():
    raw = "Bonjour\x00 le\x02 monde\x03\u200b\r\n\r\n\r\n\r\nLigne   avec\t espaces  \x07"
    out = normalize_text(raw)
    assert out == "Bonjour le monde\n\nLigne avec espaces"
    assert "\x00" not in out and "\x02" not in out


def test_normalize_text_handles_none_and_unicode():
    assert normalize_text(None) == "" and normalize_text("e\u0301") == "é"


@pytest.mark.parametrize("raw,expected", [
    ("../../etc/passwd", "passwd"), ("C:\\Users\\x\\scan.pdf", "scan.pdf"), ("a\x00b.pdf", "ab.pdf"),
    ("", "document"), ("   ...  ", "document"), ("rapport\u202egpj.exe", "rapportgpj.exe"),
])
def test_sanitize_filename(raw, expected):
    assert v.sanitize_filename(raw) == expected


def test_sanitize_filename_length_limit_keeps_extension():
    name = v.sanitize_filename("a" * 400 + ".pdf")
    assert len(name) <= 255 and name.endswith(".pdf")


def test_sniff_kind():
    assert v.sniff_kind(b"%PDF-1.7 ...") == "pdf"
    assert v.sniff_kind(b"\x89PNG\r\n\x1a\n....") == "png"
    assert v.sniff_kind(b"\xff\xd8\xff\xe0") == "jpeg"
    assert v.sniff_kind(b"MZ\x90") is None


def test_storage_rejects_path_traversal(tmp_path):
    st = LocalStorage(tmp_path)
    with pytest.raises(ValueError):
        st.path_for("../../etc/passwd")
    assert st.path_for("ab12cd").parent.name == "ab"


def test_password_policy():
    assert password_is_strong("Sup3r-secret-mdp") and not password_is_strong("court1")
    assert not password_is_strong("uniquementdeslettres") and not password_is_strong("1234567890123")


def test_tokens_are_hashed_not_stored_raw():
    assert hash_token("abc") != "abc" and len(hash_token("abc")) == 64 and hash_token("abc") == hash_token("abc")


def test_i18n_catalogs_have_identical_keys():
    assert set(MESSAGES["fr"]) == set(MESSAGES["en"])


def test_i18n_helpers():
    assert parse_accept_language("en-GB,en;q=0.9,fr;q=0.8") == "en"
    assert parse_accept_language("fr-CH, en;q=0.5") == "fr"
    assert parse_accept_language("de-DE") == "fr" and parse_accept_language(None, "en") == "en"
    assert "25 Mo" in translate("FILE_TOO_LARGE", "fr", max_mb=25)
    assert "25 MB" in translate("FILE_TOO_LARGE", "en", max_mb=25)
    assert translate("CODE_INCONNU", "en") == "CODE_INCONNU"


def test_production_refuses_insecure_configuration(monkeypatch):
    from app.core.config import Settings

    with pytest.raises(RuntimeError):
        Settings(env="prod", secret_key="change-me-in-production", cookie_secure=True, queue_mode="rq").validate_for_runtime()
    with pytest.raises(RuntimeError):
        Settings(env="prod", secret_key="x" * 40, cookie_secure=False).validate_for_runtime()
    Settings(env="prod", secret_key="x" * 40, cookie_secure=True, queue_mode="rq").validate_for_runtime()
