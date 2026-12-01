"""Stockage des fichiers originaux, hors répertoire public, sous des noms générés par le serveur."""

from __future__ import annotations

import secrets
import shutil
from pathlib import Path
from typing import Protocol

from app.core.config import get_settings


class Storage(Protocol):
    def new_key(self) -> str: ...
    def path_for(self, key: str) -> Path: ...
    def delete(self, key: str) -> None: ...


class LocalStorage:
    """Volume protégé en local. Pour la production à grande échelle, implémenter la même interface
    au-dessus d'un stockage objet (S3, MinIO...)."""

    def __init__(self, root: Path | None = None) -> None:
        self.root = (root or get_settings().storage_dir).resolve()
        (self.root / "originals").mkdir(parents=True, exist_ok=True)
        (self.root / "tmp").mkdir(parents=True, exist_ok=True)

    @property
    def tmp_dir(self) -> Path:
        return self.root / "tmp"

    def new_key(self) -> str:
        return secrets.token_hex(24)

    def path_for(self, key: str) -> Path:
        if not key.isalnum():  # défense en profondeur : aucune traversée de répertoire possible
            raise ValueError("clé de stockage invalide")
        return self.root / "originals" / key[:2] / key

    def adopt(self, tmp_path: Path, key: str) -> Path:
        dest = self.path_for(key)
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(tmp_path), dest)
        dest.chmod(0o600)
        return dest

    def delete(self, key: str) -> None:
        try:
            self.path_for(key).unlink(missing_ok=True)
        except ValueError:
            pass


def get_storage() -> LocalStorage:
    return LocalStorage()
