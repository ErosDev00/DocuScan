#!/usr/bin/env bash
# Sauvegarde : base PostgreSQL (pg_dump) + fichiers originaux (archive tar).
# MODE=docker (défaut) : utilise `docker compose` ; MODE=native : utilise pg_dump et STORAGE_DIR locaux.
# Usage : ./scripts/backup.sh [dossier_de_sortie]
set -euo pipefail
OUT="${1:-./backups}"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
MODE="${MODE:-docker}"
mkdir -p "$OUT"
DB_FILE="$OUT/docuscan-$STAMP.sql.gz"
FILES_FILE="$OUT/docuscan-files-$STAMP.tar.gz"

if [ "$MODE" = "docker" ]; then
  docker compose exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" --no-owner' | gzip > "$DB_FILE"
  docker compose exec -T api tar -C /data/storage -czf - originals > "$FILES_FILE"
else
  : "${DATABASE_URL:?DATABASE_URL requis en mode native}"
  : "${STORAGE_DIR:?STORAGE_DIR requis en mode native}"
  PGURL="${DATABASE_URL/postgresql+psycopg/postgresql}"
  pg_dump "$PGURL" --no-owner | gzip > "$DB_FILE"
  tar -C "$STORAGE_DIR" -czf "$FILES_FILE" originals
fi
echo "Sauvegarde terminée :"
ls -l "$DB_FILE" "$FILES_FILE"
