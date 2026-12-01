"""Normalisation du texte extrait : retire les caractères de contrôle dangereux, harmonise les espaces."""

from __future__ import annotations

import re
import unicodedata

# NUL interdit par PostgreSQL ; \x02/\x03 sont réservés aux marqueurs de surlignage de la recherche.
_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\u200b\u200c\u200d\u2060\ufeff\u202a-\u202e\u2066-\u2069]")
_SPACES = re.compile(r"[ \t\u00a0\u2000-\u200a\u202f\u205f]+")
_BLANK_LINES = re.compile(r"\n{3,}")


def normalize_text(raw: str | None) -> str:
    if not raw:
        return ""
    text = unicodedata.normalize("NFC", raw.replace("\r\n", "\n").replace("\r", "\n"))
    text = _CONTROL.sub("", text)
    text = "\n".join(_SPACES.sub(" ", line).strip() for line in text.split("\n"))
    return _BLANK_LINES.sub("\n\n", text).strip()
