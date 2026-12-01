"""Outils en ligne de commande : python -m app.cli <commande>."""

from __future__ import annotations

import argparse
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

from app.core.config import get_settings
from app.core.logging import configure_logging


def cmd_create_admin(args: argparse.Namespace) -> int:
    from app.core.security import hash_password, password_is_strong
    from app.db.models import User
    from app.db.session import session_scope

    if not password_is_strong(args.password):
        print(f"Mot de passe trop faible : {get_settings().min_password_length} caractères minimum, "
              "avec lettres et chiffres.", file=sys.stderr)
        return 2
    with session_scope() as db:
        email = args.email.strip().lower()
        user = db.query(User).filter(User.email == email).one_or_none()
        if user:
            user.role, user.is_active, user.password_hash = "admin", True, hash_password(args.password)
            print(f"Compte existant promu administrateur : {email}")
        else:
            db.add(User(email=email, password_hash=hash_password(args.password), role="admin"))
            print(f"Administrateur créé : {email}")
    return 0


def cmd_generate_samples(args: argparse.Namespace) -> int:
    from app.devtools.samples import generate_all

    for path in generate_all(Path(args.out)):
        print(path)
    return 0


def cmd_seed_demo(args: argparse.Namespace) -> int:
    """Crée deux comptes de démonstration et importe les documents d'exemple (traités de façon synchrone)."""
    import hashlib
    import tempfile

    from app.core.runtime_settings import load_runtime_settings
    from app.core.security import hash_password
    from app.db.models import Document, User
    from app.db.session import session_scope
    from app.devtools.samples import generate_all
    from app.documents import service
    from app.documents.storage import LocalStorage
    from app.ocr.pipeline import process_job

    password = args.password
    storage = LocalStorage()
    with tempfile.TemporaryDirectory() as tmp:
        files = {f.name: f for f in generate_all(Path(tmp))}
        for email in ("demo@docuscan.local", "demo2@docuscan.local"):
            with session_scope() as db:
                user = db.query(User).filter(User.email == email).one_or_none()
                if user is None:
                    user = User(email=email, password_hash=hash_password(password), role="user")
                    db.add(user)
                    db.flush()
                print(f"Compte de démonstration : {email}")
        plan = [("cours-physique-texte.pdf", "fra", "Cours"), ("cours-physique-scan.pdf", "fra", "Cours"),
                ("courrier-administratif.png", "fra", "Courriers"), ("annual-report-en.jpg", "eng", "Reports"),
                ("fichier-corrompu.pdf", "fra", "À vérifier")]
        from fastapi import UploadFile

        with session_scope() as db:
            owner = db.query(User).filter(User.email == "demo@docuscan.local").one()
            runtime = load_runtime_settings(db)
            for name, lang, folder in plan:
                sha = hashlib.sha256(files[name].read_bytes()).hexdigest()
                if db.query(Document.id).filter(Document.owner_id == owner.id, Document.sha256 == sha).first():
                    continue
                with files[name].open("rb") as fh:
                    upload = UploadFile(file=fh, filename=name, size=files[name].stat().st_size)
                    _, job = service.create_document_from_upload(
                        db, owner, upload, language=lang, folder=folder, runtime=runtime, storage=storage)
                process_job(job.id)
                print(f"  importé et traité : {name}")
    print(f"\nConnexion : demo@docuscan.local / {password}")
    return 0


def cmd_purge_expired(args: argparse.Namespace) -> int:
    """Supprime les documents plus anciens que la durée de conservation configurée (0 = désactivé)."""
    from app.core.audit import record_audit
    from app.core.runtime_settings import load_runtime_settings
    from app.db.models import Document
    from app.db.session import session_scope
    from app.documents.storage import LocalStorage

    storage, removed = LocalStorage(), 0
    with session_scope() as db:
        days = load_runtime_settings(db).retention_days
        if days <= 0:
            print("Conservation illimitée : rien à purger.")
            return 0
        limit = datetime.now(UTC) - timedelta(days=days)
        for doc in db.query(Document).filter(Document.created_at < limit).all():
            storage.delete(doc.storage_key)
            record_audit(db, "document.purged", document_id=doc.id, retention_days=days)
            db.delete(doc)
            removed += 1
    print(f"{removed} document(s) purgé(s) (conservation : {days} jours).")
    return 0


def cmd_recover_jobs(args: argparse.Namespace) -> int:
    from app.db.session import session_scope
    from app.workers.recovery import recover_stale_jobs

    with session_scope() as db:
        print(recover_stale_jobs(db))
    return 0


def cmd_check(args: argparse.Namespace) -> int:
    """Diagnostic de l'installation : base, Redis, Tesseract et langues."""
    from sqlalchemy import text

    from app.db.session import session_scope
    from app.ocr.engine import installed_languages
    from app.workers.queue import redis_available

    ok = True
    try:
        with session_scope() as db:
            db.execute(text("SELECT 1"))
            fts = db.execute(text("SELECT count(*) FROM pg_ts_config WHERE cfgname LIKE 'docuscan_%'")).scalar()
        print(f"[OK] PostgreSQL joignable ; configurations de recherche : {fts}/2")
        ok &= fts == 2
    except Exception as exc:
        print(f"[ERREUR] PostgreSQL : {type(exc).__name__} (migrations appliquées ? `alembic upgrade head`)")
        ok = False
    if get_settings().queue_mode == "rq":
        up = redis_available()
        print(f"[{'OK' if up else 'ERREUR'}] Redis")
        ok &= up
    langs = sorted(installed_languages())
    print(f"[{'OK' if langs else 'ERREUR'}] Tesseract, langues installées : {', '.join(langs) or 'aucune'}")
    ok &= bool(langs)
    return 0 if ok else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.cli", description="Outils d'administration DocuScan")
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("create-admin", help="Créer (ou promouvoir) un administrateur")
    p.add_argument("--email", required=True)
    p.add_argument("--password", required=True)
    p.set_defaults(func=cmd_create_admin)
    p = sub.add_parser("generate-samples", help="Générer les documents de démonstration fictifs")
    p.add_argument("--out", default="sample-data")
    p.set_defaults(func=cmd_generate_samples)
    p = sub.add_parser("seed-demo", help="Créer des comptes et documents de démonstration")
    p.add_argument("--password", default="Demo-Passw0rd!")
    p.set_defaults(func=cmd_seed_demo)
    sub.add_parser("purge-expired", help="Purger les documents expirés").set_defaults(func=cmd_purge_expired)
    sub.add_parser("recover-jobs", help="Reprendre les tâches interrompues").set_defaults(func=cmd_recover_jobs)
    sub.add_parser("check", help="Diagnostic de l'installation").set_defaults(func=cmd_check)
    args = parser.parse_args(argv)
    configure_logging("WARNING")
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
