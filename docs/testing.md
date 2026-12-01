# Tests et recette

Résultats **mesurés lors de la réalisation** (PostgreSQL 16, Redis 7, Tesseract 5 fr+eng, Chromium 131 ; 1 CPU, 4 Go ; hors Docker).

| Suite | Commande | Résultat |
| --- | --- | --- |
| Backend (API, pipeline, recherche, sécurité) | `cd backend && python -m pytest --cov=app` | **105 tests réussis**, couverture des lignes **84 %** |
| Frontend (i18n, composants, client API, pages) | `cd frontend && npm test` | **23 tests réussis** ; `npm run build` (types + compilation) réussi |
| Bout en bout (navigateur réel) | `npx playwright test` | **8 tests réussis** (application complète, mode `QUEUE_MODE=thread`) |
| File Redis + worker RQ, arrêt brutal | `python scripts/rq_integration_check.py` | Réussi : traitement par le worker, reprise après `kill -9`, 8 pages sans doublon, 2 tentatives |
| Sauvegarde / restauration | `scripts/backup.sh`, `scripts/restore.sh` (`MODE=native`) | Réussi : 7 documents, 21 pages, 4 comptes, fichiers identiques |

Non exécuté dans l'environnement de réalisation : les commandes Docker (`docker compose …`), la CI GitHub Actions
(fichier `.github/workflows/ci.yml` fourni), et une installation sur machine vierge suivant le README (à faire à la réception).
La couverture n'inclut pas `app/cli.py` ni `app/workers/run.py` (couverts par les vérifications manuelles ci-dessus).

Les tests backend s'exécutent sur un **vrai PostgreSQL** (migrations Alembic appliquées à une base vierge) et un **vrai Tesseract** :
aucune simulation de la base ni de l'OCR, sauf pour injecter volontairement des pannes.

## Correspondance avec les scénarios de l'annexe B

| Scénario | Tests |
| --- | --- |
| T-001 PDF natif sans OCR superflu | `test_t001_native_pdf_text_extracted_without_ocr` |
| T-002 PDF scanné traité par OCR page par page | `test_t002_scanned_pdf_goes_through_ocr_page_by_page`, `test_images_are_recognised`, `test_rotated_image_is_straightened` |
| T-003 contenu incohérent avec l'extension | `test_t003_wrong_content_with_pdf_extension_is_refused`, `test_png_renamed_to_pdf_is_a_mismatch` ; e2e T-003/T-006 |
| T-004 terme page 4 → extrait et lien | `test_t004_term_on_page_4_returns_page_snippet_and_link` ; e2e T-001/T-002/T-004 |
| T-005 isolation entre utilisateurs | `test_t005_user_cannot_access_another_users_document`, `test_t005_search_never_returns_other_users_content` ; e2e T-005 |
| T-006 PDF corrompu → échec explicite, file non bloquée | `test_t006_corrupted_pdf_fails_with_clear_message_and_worker_continues`, `test_error_message_is_translated` |
| T-007 suppression | `test_t007_delete_removes_access_index_and_file` ; e2e T-007 |
| T-008 doublon | `test_t008_duplicate_policy_is_defined_and_per_user` |
| T-009 aucun résultat | `test_t009_no_result_is_not_an_error` ; e2e T-009 |
| T-010 redémarrage du worker | `test_t010_interrupted_job_is_recovered_after_restart`, `test_t010_interrupted_job_beyond_attempts_fails_explicitly` ; `rq_integration_check.py` |

Autres garanties testées : tentatives limitées et erreurs définitives non relancées, échec partiel de page, document supprimé en cours
de traitement, exécution en double sans effet, absence de fichiers temporaires résiduels, limites (taille, pages, quota, langue),
filtres/tri/pagination, injection SQL et HTML, journaux sans contenu, administration et audit, bilinguisme (parité des clés, bascule,
messages serveur selon `Accept-Language`).

## Exécuter les tests chez vous

```bash
# PostgreSQL local avec une base vide docuscan_test (voir README)
export TEST_DATABASE_URL=postgresql+psycopg://docuscan:docuscan@localhost:5432/docuscan_test
cd backend && pip install -e ".[dev]" && python -m pytest --cov=app

# E2E : application démarrée (http://localhost:8080) avec seed-demo et un administrateur
cd frontend && npx playwright install chromium && npx playwright test
CAPTURE=1 npx playwright test e2e/screenshots.spec.ts      # régénère docs/screenshots/
```
Les tests e2e `administration` utilisent les variables d'environnement `E2E_ADMIN_EMAIL` et `E2E_ADMIN_PASSWORD`. Ces deux variables doivent être configurées dans l'environnement de test avant l'exécution des tests.