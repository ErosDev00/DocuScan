"""Validation des fichiers importés : extension, type réel (signature), taille, protections."""

from __future__ import annotations

import re
import unicodedata
from pathlib import PurePosixPath, PureWindowsPath

ALLOWED_EXTENSIONS = {".pdf": "pdf", ".png": "png", ".jpg": "jpeg", ".jpeg": "jpeg"}
MIME_BY_KIND = {"pdf": "application/pdf", "png": "image/png", "jpeg": "image/jpeg"}
_CONTROL = re.compile(r"[\x00-\x1f\x7f\u202a-\u202e\u2066-\u2069]")  # contrôles et surcharges bidi


def sanitize_filename(raw: str | None) -> str:
    """Nom d'affichage sûr : sans chemin, sans caractères de contrôle, 255 caractères max.
    Le nom d'origine n'est jamais utilisé pour écrire sur le disque."""
    name = (raw or "").replace("\\", "/")
    name = PurePosixPath(PureWindowsPath(name).name).name
    name = unicodedata.normalize("NFC", _CONTROL.sub("", name)).strip().strip(".")
    if not name:
        return "document"
    if len(name) > 255:
        stem, dot, ext = name.rpartition(".")
        name = (stem[: 250 - len(ext)] + dot + ext) if dot else name[:255]
    return name


def extension_of(filename: str) -> str:
    return PurePosixPath(filename.lower()).suffix


def sniff_kind(head: bytes) -> str | None:
    """Type réel d'après la signature du contenu (et non d'après l'extension)."""
    if b"%PDF-" in head[:1024]:
        return "pdf"
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if head.startswith(b"\xff\xd8\xff"):
        return "jpeg"
    return None


def clean_folder(raw: str | None) -> str | None:
    if raw is None:
        return None
    value = re.sub(r"\s+", " ", _CONTROL.sub(" ", raw)).strip()
    return value[:80] or None
