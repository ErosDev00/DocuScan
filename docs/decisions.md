# Décisions techniques et écarts par rapport au cahier des charges

| # | Décision | Raison / conséquence |
| --- | --- | --- |
| 1 | **PDF endommagé accepté à l'import, puis marqué « Échec » par le worker** ; PDF chiffré, trop long ou de type erroné **refusés immédiatement** | Le scénario T-006 exige qu'un PDF corrompu passe en échec visible et relançable ; les autres anomalies sont détectables sans traitement et refusées avec une explication |
| 2 | Doublons : même empreinte SHA-256 **pour un même utilisateur** → 409 ; un autre utilisateur peut importer le même fichier | Politique définie et testée (T-008) sans fuite d'information entre comptes |
| 3 | Pas de filtre « propriétaire » dans la recherche | Isolation stricte : chaque utilisateur ne voit que ses documents, et l'administrateur ne lit pas les contenus |
| 4 | Index plein texte **bilingue** (FR+EN) calculé par PostgreSQL | Fonctionne pour les documents mixtes sans dépendre de la langue OCR déclarée ; coût : index environ double |
| 5 | Champ **dossier** ajouté aux documents | Répond au filtrage par dossier (recherche avancée) avec une conception simple |
| 6 | Sessions côté serveur + jeton CSRF + contrôle d'origine, plutôt que des JWT | Révocation immédiate (déconnexion, désactivation de compte) |
| 7 | Messages d'erreur traduits côté serveur selon `Accept-Language` ; textes de l'interface dans `fr.ts` / `en.ts` | Une seule source pour les erreurs ; test de parité des clés FR/EN |
| 8 | Texte natif d'un PDF utilisé si la page contient au moins 25 caractères ; sinon OCR ; si l'OCR trouve moins de texte que le natif, le natif est conservé | Évite un OCR inutile sans perdre les PDF à très peu de texte |
| 9 | `QUEUE_MODE=thread` pour un démarrage sans Redis | Facilite l'installation locale ; `rq` reste le mode de production |
| 10 | Aperçu PDF par la visionneuse du navigateur (pas de pdf.js) | Moins de dépendances ; limite documentée |
| 11 | Paramètres modifiables par l'administrateur stockés en base, valeurs par défaut en variables d'environnement | Changement sans redémarrage ; effet sur les imports suivants |
| 12 | Texte des pages supprimé en cas d'échec définitif du document | L'index ne contient jamais un document à moitié traité |
