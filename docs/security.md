# Sécurité et confidentialité

| Sujet | Mise en œuvre | Vérifié par |
| --- | --- | --- |
| Mots de passe | Argon2id ; jamais journalisés ; 10 caractères minimum, lettres + chiffres | `test_passwords_are_hashed_with_argon2id` |
| Sessions | Jeton aléatoire stocké **haché** (HMAC-SHA256) ; expiration (12 h par défaut) ; révocation à la déconnexion et à la désactivation du compte | `test_login_logout_session_required`, `test_deactivating_an_account_revokes_open_sessions`, `test_session_expiry` |
| Cookies | `HttpOnly`, `SameSite=Lax`, `Secure` en production | `test_cookie_flags` |
| CSRF | Jeton lié à la session (en-tête `X-CSRF-Token`) + contrôle de l'en-tête `Origin` sur toute requête modifiante | `test_csrf_token_required_on_unsafe_methods`, `test_foreign_origin_rejected` |
| Authentification sans fuite | Même réponse et même temps de calcul pour compte inconnu, mot de passe faux ou compte désactivé | `test_generic_login_error_does_not_reveal_account` |
| Limitation de débit | Connexion, inscription, import, recherche (réponse 429 + `Retry-After`) | `test_login_rate_limit` |
| Isolation des documents | Contrôle du propriétaire sur chaque route ; document d'autrui → 404 ; filtre `owner_id` dans la requête de recherche | `test_t005_*` |
| Fichiers | Type réel vérifié par signature ; extension cohérente ; nom serveur aléatoire ; nom affiché assaini ; PDF chiffré refusé ; limites de taille, pages, pixels, quota | `test_documents.py` |
| Service des fichiers | Après contrôle d'accès ; `Content-Type` issu de la base ; `nosniff` ; chemin disque jamais exposé | `test_file_download_headers_and_content` |
| Injection | Requêtes SQL paramétrées ; tri en liste blanche ; extraits sans HTML (marqueurs + React) | `test_injection_strings_are_inert`, `test_html_in_filename_and_text_is_never_interpreted` |
| Journaux | JSON structuré ; jamais de contenu OCR, de terme recherché, de mot de passe, de jeton ; erreurs 500 sans détail (identifiant de requête seulement) | `test_search_terms_are_never_logged`, `test_unhandled_error_does_not_leak_details` |
| Administration | N'expose ni contenu ni noms de fichiers ; ne peut pas lire les documents des autres ; protections « dernier administrateur » | `test_admin_stats_expose_no_filenames_or_content` |
| Configuration | `ENV=prod` refuse de démarrer sans `SECRET_KEY` solide ni `COOKIE_SECURE=true` | `test_production_refuses_insecure_configuration` |
| En-têtes | `X-Content-Type-Options`, `Referrer-Policy`, `X-Frame-Options`, `Cache-Control: no-store` (API) ; CSP stricte dans nginx | revue de `nginx.conf` |

## À prévoir par l'exploitant

HTTPS (reverse proxy ou plateforme), chiffrement du disque / des sauvegardes, rotation des journaux, mise à jour des images
et dépendances, politique de conservation (`RETENTION_DAYS` + tâche planifiée `purge-expired`), et analyse de conformité
(ex. protection des données personnelles) si des documents réels sont traités. Voir [limitations.md](limitations.md).
