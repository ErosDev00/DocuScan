#!/usr/bin/env bash
# Restauration : ATTENTION, remplace le contenu de la base et des fichiers de la cible.
# Usage : ./scripts/restore.sh docuscan-AAAA.sql.gz docuscan-files-AAAA.tar.gz
# MODE=docker (défaut) ou MODE=native (RESTORE_DATABASE_URL et STORAGE_DIR requis).
set -euo pipefail
DB_FILE="${1:?fichier .sql.gz requis}"
FILES_FILE="${2:?fichier .tar.gz requis}"
MODE="${MODE:-docker}"

if [ "$MODE" = "docker" ]; then
  read -r -p "Cette opération remplace la base et les fichiers actuels. Taper OUI pour continuer : " ok
  [ "$ok" = "OUI" ] || { echo "Annulé."; exit 1; }
  docker compose stop api worker
  docker compose exec -T db sh -c 'psql -U "$POSTGRES_USER" -d postgres -c "DROP DATABASE IF EXISTS \"$POSTGRES_DB\"" -c "CREATE DATABASE \"$POSTGRES_DB\" OWNER \"$POSTGRES_USER\""'
  gunzip -c "$DB_FILE" | docker compose exec -T db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -q'
  docker compose run --rm --no-deps -T -u root api sh -c 'rm -rf /data/storage/originals && tar -C /data/storage -xzf - && chown -R docuscan:docuscan /data/storage' < "$FILES_FILE"
  docker compose up -d api worker
else
  : "${RESTORE_DATABASE_URL:?RESTORE_DATABASE_URL requis (base cible, déjà créée et vide)}"
  : "${STORAGE_DIR:?STORAGE_DIR requis}"
  PGURL="${RESTORE_DATABASE_URL/postgresql+psycopg/postgresql}"
  gunzip -c "$DB_FILE" | psql "$PGURL" -q -v ON_ERROR_STOP=1 >/dev/null
  rm -rf "$STORAGE_DIR/originals"; mkdir -p "$STORAGE_DIR"
  tar -C "$STORAGE_DIR" -xzf "$FILES_FILE"
fi
echo "Restauration terminée. Vérifiez avec : python -m app.cli check"
