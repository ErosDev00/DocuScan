from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.db.models import AuditEvent


def record_audit(
    db: Session,
    event_type: str,
    *,
    actor_id: int | None = None,
    document_id: uuid.UUID | None = None,
    **meta: Any,
) -> None:
    """Ajoute un événement d'audit (métadonnées minimales : jamais de contenu OCR ni de mot de passe)."""
    db.add(AuditEvent(event_type=event_type, actor_id=actor_id, document_id=document_id, meta=meta))
