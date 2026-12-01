# Limites connues et feuille de route

## Limites connues

- **Qualité OCR** : dépend de la netteté et de la résolution ; les écritures manuscrites, tableaux complexes et mises en page multi-colonnes ne sont pas traités de façon spécifique (l'ordre de lecture est celui de Tesseract). Un avertissement signale les pages vides, quasi vides ou de faible confiance.
- **Langues** : français et anglais installés ; autres langues possibles en ajoutant les paquets Tesseract.
- **Recherche** : lexicale (mots, racines, expressions). Pas de tolérance aux fautes de frappe ni de recherche sémantique ; les suggestions affichées sont des conseils fixes. Les références (« DOSSIER-2026-0457 ») sont trouvées, mais une faute d'OCR dans la référence empêche la correspondance.
- **Import volumineux** : le serveur d'application reçoit l'intégralité du fichier avant de pouvoir le refuser ; le rejet précoce repose sur `Content-Length` et sur la limite nginx.
- **Limitation de débit** : compteur en mémoire, local à chaque processus API (pas partagé entre plusieurs instances).
- **Aperçu PDF** : utilise la visionneuse PDF du navigateur ; certains navigateurs mobiles ou environnements sans visionneuse affichent un cadre vide (le texte extrait et le téléchargement restent disponibles).
- **Suivi du traitement** : interrogation périodique (2 à 3 s), pas de notification poussée.
- **Compte** : pas de réinitialisation de mot de passe par e-mail, pas de double authentification, pas de vérification d'adresse e-mail.
- **Conservation** : la purge selon `RETENTION_DAYS` est une commande à planifier, pas un processus automatique.
- **Stockage** : disque local ; pas de chiffrement applicatif des fichiers au repos (à assurer au niveau du disque).
- **Mise à l'échelle** : dimensionné pour une instance unique ; la charge réelle (nombre de pages, concurrence d'OCR) reste à mesurer sur votre matériel.
- **Docker** : fichiers fournis et analysés, mais non exécutés dans l'environnement de réalisation (voir docs/testing.md).

## Feuille de route (à transformer en tickets)

1. Compteur de débit partagé (Redis) et notifications de fin de traitement.
2. Tolérance aux fautes (`pg_trgm`) et suggestions « vouliez-vous dire ».
3. Recherche hybride (lexicale + vecteurs) ; moteur dédié si le volume l'exige.
4. Stockage objet (S3/MinIO) et chiffrement des fichiers.
5. Réinitialisation de mot de passe, double authentification, partage de documents entre utilisateurs.
6. Détection des tableaux et de l'ordre de lecture multi-colonnes ; prétraitement avancé (redressement fin, binarisation adaptative).
7. Export des résultats et des textes (TXT, PDF consultable).
