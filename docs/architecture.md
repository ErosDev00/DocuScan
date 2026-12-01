# Architecture

## Composants

| Composant | Technologie | Rôle |
| --- | --- | --- |
| Interface | React 18, TypeScript, Vite, react-router | Pages, bascule FR/EN, accessibilité (libellés, focus, `aria-live`) |
| API | FastAPI, SQLAlchemy 2, Alembic | Authentification, documents, recherche, administration |
| Worker | RQ + PyMuPDF + Tesseract | Extraction du texte, OCR, nouvelle tentative, reprise |
| Base | PostgreSQL 16 | Métadonnées, texte par page, index plein texte (`tsvector` + GIN), audit |
| File | Redis 7 | Transmission des tâches au worker |
| Fichiers | Volume local (`LocalStorage`) | Originaux sous des noms aléatoires, hors répertoire public |

`LocalStorage` et `SearchBackend` sont des interfaces : le stockage objet (S3/MinIO) ou un moteur de recherche dédié
(OpenSearch) peuvent être branchés sans toucher aux routes.

## Structure du dépôt

```
backend/app/
  api/v1/        routes : auth, documents, search, admin, meta (health, config, stats)
  core/          configuration, sécurité, sessions/CSRF, erreurs, i18n des messages, journaux, audit, limitation de débit
  db/            modèles SQLAlchemy et session
  documents/     import, validation, stockage
  ocr/           moteur Tesseract, pipeline, normalisation du texte
  search/        recherche plein texte
  workers/       file d'attente, tâches, reprise, point d'entrée du worker
  devtools/      génération des documents de démonstration fictifs
backend/alembic/ migrations         backend/tests/ tests
frontend/src/    pages, composants, api, i18n (fr.ts / en.ts)            frontend/e2e/ tests de bout en bout
scripts/         sauvegarde, restauration, mesures, vérification Redis/RQ
```

## Modèle de données

`users` · `sessions` (jeton haché, jeton CSRF, expiration, révocation) · `documents` (propriétaire, empreinte SHA-256,
statut, langue OCR, dossier, progression) · `page_texts` (texte, méthode native/OCR, confiance, avertissement,
`search_vector` calculé par PostgreSQL) · `processing_jobs` (statut, tentatives, battement de cœur, code d'erreur) ·
`audit_events` · `app_settings`.

Contraintes qui portent la robustesse : unicité `(document, page)` (pas de doublon à la relance), unicité
`(propriétaire, empreinte)` (doublons), **index unique partiel** « une seule tâche active par document ».

## Recherche

L'index est **bilingue** : chaque page est indexée avec deux configurations (`docuscan_fr`, `docuscan_en`) qui retirent les
accents puis appliquent la racinisation. La requête est interprétée avec `websearch_to_tsquery` dans les deux
configurations ; la permission (`owner_id`) est appliquée **dans la requête SQL**. Les extraits sont produits par
`ts_headline` avec des marqueurs de contrôle (`\u0002`…`\u0003`), jamais du HTML : l'interface les transforme en `<mark>`.

## Robustesse du traitement

1. Réservation atomique de la tâche (`UPDATE … WHERE status='queued'`) : une exécution en double est ignorée.
2. Une page est enregistrée (et validée) à la fois ; un battement de cœur est mis à jour à chaque page.
3. Erreur définitive (PDF illisible, langue absente, fichier altéré…) → échec explicite, jamais relancé automatiquement.
4. Erreur inattendue → jusqu'à 3 tentatives avec délai croissant (10, 30, 90 s).
5. Au démarrage de l'API et du worker, les tâches `running` sans battement de cœur récent sont remises en file ou, si
   les tentatives sont épuisées, marquées en échec (`WORKER_INTERRUPTED`).
6. Un échec de page isolée n'arrête pas le document : la page reçoit l'avertissement `OCR_PAGE_FAILED`.
