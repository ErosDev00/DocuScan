# DocuScan

Application web qui **extrait le texte de documents scannés (PDF ou images) par OCR et le rend recherchable** :
l'utilisateur importe ses documents, suit le traitement, consulte le texte page par page et retrouve un passage
en quelques secondes, avec l'extrait et un lien direct vers la bonne page. L'interface est disponible en
**français et en anglais** (bascule instantanée, choix mémorisé).

> Projet réalisé d'après le cahier des charges `Cahier_des_charges_DocuScan.docx`. Les écarts et choix de
> conception sont listés dans [docs/decisions.md](docs/decisions.md) ; les limites dans [docs/limitations.md](docs/limitations.md).

![Recherche](docs/screenshots/05-recherche-resultats.png)

## Fonctionnalités

- Comptes (inscription, connexion, déconnexion), rôles **utilisateur** et **administrateur**, sessions révocables.
- Import PDF / PNG / JPG / JPEG (un ou plusieurs fichiers, progression, glisser-déposer), validation du **type réel**
  du fichier, limites de taille, de pages et de quota, détection des doublons, dossiers.
- Traitement asynchrone (Redis + worker) : texte natif des PDF extrait **sans OCR superflu**, OCR Tesseract (fr, en)
  pour les pages scannées, redressement automatique des pages tournées, avertissements de qualité par page.
- Recherche plein texte PostgreSQL : accents et casse ignorés, racinisation FR/EN, `"expression exacte"`, `OR`, `-exclusion`,
  extraits surlignés, filtres (type, dossier, dates), tri, pagination, ouverture du document à la page trouvée.
- Tâches en échec visibles, **relançables** ; reprise automatique après redémarrage du worker.
- Administration : statistiques, utilisateurs (activation, rôle, quota), paramètres, journal d'audit — **sans accès au contenu**
  ni aux noms des documents des utilisateurs.
- Sécurité : Argon2id, cookies HttpOnly, protection CSRF, contrôle d'origine, limitation de débit, journaux sans contenu OCR.

## Architecture

```mermaid
flowchart LR
  U[Navigateur<br/>React + TypeScript] -->|HTTPS /api/v1| N[nginx]
  N --> A[API FastAPI]
  A --> P[(PostgreSQL<br/>métadonnées + index plein texte)]
  A --> F[(Fichiers originaux<br/>volume protégé)]
  A -->|mise en file| R[(Redis)]
  R --> W[Worker OCR<br/>RQ + PyMuPDF + Tesseract]
  W --> P
  W --> F
```

```mermaid
flowchart TD
  S[Tâche réservée<br/>UPDATE atomique] --> V[Contrôle du fichier<br/>présence, empreinte SHA-256]
  V --> T{Type}
  T -->|PDF| Q{Page : texte natif<br/>≥ 25 caractères ?}
  T -->|Image| O
  Q -->|oui| N2[Texte natif]
  Q -->|non| O[Rendu + prétraitement<br/>orientation, contraste → OCR]
  N2 --> NM[Normalisation du texte]
  O --> NM
  NM --> W2[Enregistrement de la page<br/>+ battement de cœur]
  W2 -->|page suivante| Q
  W2 -->|fin| Z[Statut terminé<br/>index tsvector calculé par PostgreSQL]
  V -. erreur définitive .-> E[Échec explicite, relançable]
  O -. erreur temporaire .-> RT[Nouvelle tentative<br/>3 max, délai croissant]
```

Détails : [docs/architecture.md](docs/architecture.md).

## Démarrage rapide (Docker)

Prérequis : Docker et Docker Compose v2.

```bash
cp .env.example .env            # puis modifier au minimum POSTGRES_PASSWORD et SECRET_KEY
docker compose up --build -d
docker compose exec api python -m app.cli seed-demo     # facultatif : comptes et documents de démonstration
```

Ouvrir <http://localhost:8080>. L'administrateur est créé au premier démarrage avec `ADMIN_EMAIL` / `ADMIN_PASSWORD`
du fichier `.env`. Compte de démonstration : `demo@docuscan.local` / `Demo-Passw0rd!` (après `seed-demo`).

Les migrations sont exécutées par un service dédié (`migrate`) avant le démarrage de l'API et du worker.
Documentation interactive de l'API : <http://localhost:8080/api/docs>.

## Installation sans Docker (Ubuntu/Debian)

```bash
sudo apt install tesseract-ocr tesseract-ocr-fra tesseract-ocr-eng postgresql fonts-dejavu-core python3-venv nodejs npm
sudo -u postgres psql -c "CREATE ROLE docuscan LOGIN PASSWORD 'docuscan'" -c "CREATE DATABASE docuscan OWNER docuscan"

cd backend
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env                       # QUEUE_MODE=thread : pas besoin de Redis ni de worker séparé
alembic upgrade head
python -m app.cli create-admin --email admin@docuscan.local --password 'VOTRE_MOT_DE_PASSE_FORT'
python -m app.cli seed-demo                # facultatif

cd ../frontend && npm ci && npm run build
cd ../backend && FRONTEND_DIST=../frontend/dist ALLOWED_ORIGINS=http://localhost:8000 uvicorn app.main:app --port 8000
```

Ouvrir <http://localhost:8000>. Pour le développement de l'interface : `npm run dev` dans `frontend/` (port 5173, proxy vers l'API).
Avec Redis, utiliser `QUEUE_MODE=rq` et lancer `python -m app.workers.run` dans un second terminal.
Vérification de l'installation : `python -m app.cli check`.

## Configuration

Toutes les variables sont documentées dans [.env.example](.env.example) et [backend/app/core/config.py](backend/app/core/config.py).
Les principales :

| Variable | Rôle | Défaut |
| --- | --- | --- |
| `SECRET_KEY` | Clé de hachage des jetons de session (**obligatoire** en production, 32 caractères minimum) | à changer |
| `ENV` | `dev`, `prod` (refuse de démarrer sans `SECRET_KEY` solide ni `COOKIE_SECURE=true`) | `dev` |
| `COOKIE_SECURE` | `true` derrière HTTPS | `false` |
| `ALLOWED_ORIGINS` | Origines autorisées pour les requêtes modifiantes | `http://localhost:8080` |
| `MAX_UPLOAD_MB`, `MAX_PAGES`, `USER_QUOTA_MB` | Limites par défaut (modifiables ensuite dans l'administration) | 25 / 200 / 500 |
| `OCR_LANGUAGES`, `DEFAULT_OCR_LANGUAGE` | Langues OCR autorisées et par défaut | `fra,eng` / `fra` |
| `OCR_DPI` | Résolution de rendu des pages scannées | 200 |
| `JOB_MAX_ATTEMPTS`, `STALE_JOB_SECONDS` | Tentatives par tâche ; délai avant reprise d'une tâche interrompue | 3 / 180 |
| `QUEUE_MODE` | `rq` (production), `thread` (sans worker), `sync` (tests) | `rq` |

Pour ajouter une langue OCR (ex. espagnol) : installer `tesseract-ocr-spa` (ajouter le paquet dans `backend/Dockerfile`),
puis l'autoriser dans Administration → Paramètres.

## Tests

```bash
cd backend && python -m pytest --cov=app      # nécessite PostgreSQL (TEST_DATABASE_URL) et Tesseract
cd frontend && npm test && npm run build      # tests unitaires + vérification des types + compilation
cd frontend && npx playwright install chromium && npx playwright test   # parcours de bout en bout (application démarrée)
```

La correspondance entre les scénarios T-001 à T-010 du cahier des charges et les tests est dans [docs/testing.md](docs/testing.md),
avec les résultats **mesurés** lors de la réalisation. Mesures de performance et de précision OCR : [docs/performance.md](docs/performance.md).

## Dépannage

| Symptôme | Cause probable | Solution |
| --- | --- | --- |
| `OCR_LANGUAGE_UNAVAILABLE` | Langue Tesseract absente | Installer `tesseract-ocr-<code>` ; `python -m app.cli check` liste les langues |
| Documents bloqués « En attente » | Worker arrêté ou Redis injoignable | `docker compose logs worker redis` ; les tâches sont reprises au redémarrage |
| « Requête refusée : origine non autorisée » | `ALLOWED_ORIGINS` ne contient pas l'adresse utilisée | Ajouter l'origine exacte (schéma + hôte + port) |
| Connexion impossible derrière HTTPS | `COOKIE_SECURE` mal réglé | `true` en HTTPS, `false` en HTTP local |
| Erreur 413 à l'import | Fichier plus grand que la limite | Augmenter la limite (admin) **et** `client_max_body_size` de nginx |
| `alembic` : extension `unaccent` refusée | Droits PostgreSQL insuffisants | Créer l'extension en super-utilisateur : `CREATE EXTENSION unaccent;` |

## Exploitation

Sauvegarde/restauration (`scripts/backup.sh`, `scripts/restore.sh`), HTTPS, surveillance, RPO/RTO : [docs/operations.md](docs/operations.md).

## Licence

MIT (voir [LICENSE](LICENSE)). Les documents de `sample-data/` sont fictifs et placés dans le domaine public (CC0).
