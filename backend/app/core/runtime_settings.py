"""Paramètres modifiables par l'administrateur (stockés en base, avec valeurs par défaut issues de l'environnement)."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError
from app.db.models import AppSetting


@dataclass
class RuntimeSettings:
    max_upload_mb: int
    max_pages: int
    user_quota_mb: int
    retention_days: int
    ocr_languages: list[str]
    default_ocr_language: str

    def as_dict(self) -> dict:
        return asdict(self)


def defaults() -> RuntimeSettings:
    s = get_settings()
    return RuntimeSettings(
        max_upload_mb=s.max_upload_mb,
        max_pages=s.max_pages,
        user_quota_mb=s.user_quota_mb,
        retention_days=s.retention_days,
        ocr_languages=s.ocr_language_list,
        default_ocr_language=s.default_ocr_language,
    )


def load_runtime_settings(db: Session) -> RuntimeSettings:
    values = defaults().as_dict()
    for row in db.query(AppSetting).all():
        if row.key in values:
            try:
                values[row.key] = json.loads(row.value)
            except ValueError:
                continue
    return RuntimeSettings(**values)


_INT_RANGES = {
    "max_upload_mb": (1, 200),
    "max_pages": (1, 2000),
    "user_quota_mb": (1, 100_000),
    "retention_days": (0, 3650),
}


def validate_updates(updates: dict, installed: set[str], current: RuntimeSettings) -> dict:
    clean: dict = {}
    for key, value in updates.items():
        if key in _INT_RANGES:
            lo, hi = _INT_RANGES[key]
            if isinstance(value, bool) or not isinstance(value, int) or not lo <= value <= hi:
                raise AppError(422, "INVALID_SETTING", setting=key)
            clean[key] = value
        elif key == "ocr_languages":
            if (
                not isinstance(value, list)
                or not value
                or not all(isinstance(v, str) and v in installed for v in value)
            ):
                raise AppError(422, "LANGUAGE_NOT_ALLOWED")
            clean[key] = sorted(set(value))
        elif key == "default_ocr_language":
            if not isinstance(value, str):
                raise AppError(422, "INVALID_SETTING", setting=key)
            clean[key] = value
        else:
            raise AppError(422, "INVALID_SETTING", setting=key)
    allowed = clean.get("ocr_languages", current.ocr_languages)
    default = clean.get("default_ocr_language", current.default_ocr_language)
    if default not in allowed:
        raise AppError(422, "LANGUAGE_NOT_ALLOWED")
    return clean


def save_runtime_settings(db: Session, clean: dict) -> RuntimeSettings:
    for key, value in clean.items():
        row = db.get(AppSetting, key)
        if row is None:
            db.add(AppSetting(key=key, value=json.dumps(value)))
        else:
            row.value = json.dumps(value)
    db.flush()
    return load_runtime_settings(db)
