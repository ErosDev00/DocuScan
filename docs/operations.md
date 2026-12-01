# Exploitation

## Production (checklist)

1. HTTPS devant nginx (reverse proxy, Caddy, plateforme) ; `ENV=prod`, `COOKIE_SECURE=true`, `SECRET_KEY` aléatoire (≥ 32 caractères), `ALLOWED_ORIGINS=https://votre-domaine`.
2. Ne publier que le port du frontend ; PostgreSQL et Redis restent sur le réseau interne.
3. Worker séparé de l'API, avec limites de ressources (`mem_limit` dans `docker-compose.yml`) ; `OMP_THREAD_LIMIT=1` est déjà défini dans l'image.
4. Aligner `client_max_body_size` (nginx) avec la taille maximale d'import.
5. Tester les migrations sur une copie avant déploiement : `docker compose run --rm migrate`.
6. Surveiller : `GET /api/v1/health` (utilisé par le `HEALTHCHECK` de l'image), page d'administration (file d'attente, échecs par cause, durée médiane), espace disque du volume `storage`.
7. Planifier `docker compose exec api python -m app.cli purge-expired` (cron) si une durée de conservation est définie.
8. Journaux : JSON sur la sortie standard ; configurer la rotation (`logging.options.max-size` de Docker ou l'agrégateur de la plateforme).
9. Mettre à jour régulièrement images de base et dépendances (`pip list --outdated`, `npm outdated`).

## Sauvegarde et restauration

```bash
./scripts/backup.sh ./backups                                   # base (pg_dump) + fichiers originaux
./scripts/restore.sh backups/docuscan-AAAA.sql.gz backups/docuscan-files-AAAA.tar.gz   # remplace la base et les fichiers
python -m app.cli check                                         # contrôle après restauration
```

Base et fichiers doivent être restaurés **ensemble** (même horodatage). Le mode `MODE=native` fonctionne sans Docker
(`DATABASE_URL`, `STORAGE_DIR`, et `RESTORE_DATABASE_URL` pour la cible).

**Test réalisé lors de la réalisation** (hors Docker, PostgreSQL local) : sauvegarde puis restauration dans une base vierge →
7 documents, 21 pages, 4 comptes identiques ; fichiers originaux identiques ; recherche plein texte fonctionnelle sur la copie.
La procédure Docker (`MODE=docker`) n'a pas pu être exécutée dans cet environnement : à tester sur votre infrastructure.

**RPO / RTO** : à définir avec l'organisation. Proposition de départ : RPO 24 h (une sauvegarde quotidienne), RTO 4 h ; à
resserrer (archivage WAL PostgreSQL) si la perte d'une journée de documents est inacceptable. Tester une restauration complète
dans un environnement isolé au moins chaque trimestre.

## Reprise après incident

- Worker interrompu : redémarrer ; les tâches `running` sans battement de cœur depuis `STALE_JOB_SECONDS` sont reprises (ou marquées en échec explicite).
- Redis vidé : les tâches `queued` anciennes sont remises en file au démarrage ; l'exécution en double est sans effet (réservation atomique).
- Document en échec : bouton « Relancer le traitement » (ou `POST /documents/{id}/reprocess`).
