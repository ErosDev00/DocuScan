# API REST

Préfixe `/api/v1`. Documentation interactive (OpenAPI généré par FastAPI) : `/api/docs`. Authentification par cookie de session
(`docuscan_session`, HttpOnly) ; les requêtes modifiantes doivent envoyer l'en-tête `X-CSRF-Token` (valeur du cookie
`docuscan_csrf`, aussi renvoyée par `/auth/login` et `/auth/me`). L'en-tête `Accept-Language: fr|en` choisit la langue des messages.

| Méthode | Route | Description |
| --- | --- | --- |
| POST | `/auth/register`, `/auth/login`, `/auth/logout` | Ouvrir / fermer une session |
| GET | `/auth/me` | Utilisateur courant + jeton CSRF |
| GET | `/documents` | Liste (filtres `q`, `status`, `type`, `folder`, `date_from`, `date_to`, `sort`, `page`, `size`) |
| POST | `/documents` | Import (multipart : `file`, `language`, `folder`) → 201, statut `pending` |
| GET / PATCH / DELETE | `/documents/{id}` | Détail, changer dossier/nom, supprimer (204) |
| GET | `/documents/{id}/status` | Statut, progression, tentatives, erreur |
| GET | `/documents/{id}/pages`, `/pages/{n}` | Qualité par page ; texte (`?q=` pour le surlignage) |
| GET | `/documents/{id}/file` | Fichier original (`?download=true` pour télécharger) |
| POST | `/documents/{id}/reprocess` | Relancer (`{"force_ocr": false, "language": null}`) → 202 |
| GET | `/search` | Recherche (`q`, `sort`, `type`, `folder`, `date_from`, `date_to`, `document_id`, `page`, `size`) |
| GET | `/folders`, `/stats`, `/config`, `/health` | Dossiers, tableau de bord, configuration publique, santé |
| GET/PATCH | `/admin/stats`, `/admin/users`, `/admin/users/{id}`, `/admin/settings`, `/admin/audit` | Administration (rôle admin) |

## Codes d'erreur

Format : `{"error": {"code", "message", "status", "correlation_id", "details"?}}`. Principaux statuts : 400 requête de recherche invalide ·
401 non authentifié / session expirée · 403 interdit ou CSRF · 404 ressource absente **ou appartenant à un autre utilisateur** ·
409 doublon / tâche déjà active · 413 fichier ou quota trop grand · 415 format non pris en charge ou contenu différent de l'extension ·
422 données invalides (PDF chiffré, trop de pages, langue refusée…) · 429 trop de requêtes (en-tête `Retry-After`).

## Exemples (curl)

```bash
B=http://localhost:8080/api/v1
curl -s -c jar -X POST $B/auth/login -H 'Content-Type: application/json' \
     -d '{"email":"demo@docuscan.local","password":"Demo-Passw0rd!"}' | tee /tmp/login.json
CSRF=$(python3 -c "import json;print(json.load(open('/tmp/login.json'))['csrf_token'])")

curl -s -b jar -H "X-CSRF-Token: $CSRF" -F file=@sample-data/courrier-administratif.png -F language=fra $B/documents
curl -s -b jar "$B/search?q=%22coefficient%20de%20frottement%22&size=5"
```

Réponse de recherche (extrait) : `{"query": "...", "total": 1, "took_ms": 12, "items": [{"document_id": "…", "filename": "…",
"page_number": 4, "snippet": "… \u0002frottement\u0003 …", "matched_terms": ["frottement"], "url": "/documents/…?page=4&q=…"}]}`.
