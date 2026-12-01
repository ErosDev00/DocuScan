---
title: "DocuScan — Guide d'utilisation"
subtitle: "Importer, lire et rechercher vos documents scannés"
lang: fr-FR
toc-title: "Table des matières"
---

# 1. Présentation

DocuScan transforme vos documents scannés (PDF ou images) en documents **consultables et recherchables**. Vous importez un fichier ; l'application en extrait le texte (reconnaissance de caractères, ou OCR), conserve le numéro de chaque page, puis vous permet de retrouver un mot, une expression ou une référence parmi tous vos documents, avec l'extrait trouvé et un lien direct vers la bonne page.

Ce guide s'adresse aux **utilisateurs** (sections 3 à 9) et aux **administrateurs** (section 10). L'installation est décrite dans le fichier `README.md` du projet ; la section 2 en rappelle l'essentiel.

Les captures d'écran de ce guide proviennent de l'application réelle, avec les documents de démonstration fournis (documents fictifs).

# 2. Démarrer l'application

## 2.1 Avec Docker (recommandé)

1. Installer Docker et Docker Compose.
2. Copier `.env.example` en `.env`, puis modifier au minimum `POSTGRES_PASSWORD` et `SECRET_KEY`.
3. Lancer `docker compose up --build -d`.
4. Facultatif : charger les données de démonstration avec `docker compose exec api python -m app.cli seed-demo`.
5. Ouvrir <http://localhost:8080> dans un navigateur.

## 2.2 Comptes disponibles

| Compte | Adresse | Mot de passe | Création |
| --- | --- | --- | --- |
| Administrateur | valeur `ADMIN_EMAIL` du fichier `.env` | valeur `ADMIN_PASSWORD` | Automatique au premier démarrage |
| Démonstration | `demo@docuscan.local` | `Demo-Passw0rd!` | Commande `seed-demo` |
| Vos propres comptes | l'adresse de votre choix | 10 caractères minimum, lettres et chiffres | Page « Créer un compte » |

Changez le mot de passe administrateur du fichier `.env` avant toute utilisation réelle.

# 3. Se connecter et choisir la langue

![Page de connexion](screenshots/01-connexion.png)

1. Saisissez votre adresse e-mail et votre mot de passe, puis cliquez sur **Se connecter**.
2. Si vous n'avez pas de compte, cliquez sur **Créer un compte**, renseignez une adresse et un mot de passe (10 caractères minimum, avec des lettres et des chiffres). Vous êtes connecté dès la création.
3. En cas d'erreur, le message reste volontairement général (« Identifiants incorrects ») : il ne précise pas si l'adresse existe.
4. Votre session expire au bout de 12 heures par défaut ; l'application vous demande alors de vous reconnecter.

## 3.1 Changer la langue de l'interface

En haut à droite, le sélecteur **FR | EN** change immédiatement la langue de toute l'interface (menus, boutons, messages d'erreur du serveur, dates et nombres), sans recharger la page. Votre choix est mémorisé dans le navigateur. À la première visite, l'application suit la langue du navigateur : anglais si le navigateur est en anglais, français dans tous les autres cas.

![Recherche avec l'interface en anglais](screenshots/09-interface-anglais.png)

La langue de l'interface est indépendante de la **langue du document** choisie à l'import (voir 5.2) : vous pouvez utiliser l'interface en anglais pour traiter des documents en français.

# 4. Le tableau de bord

![Tableau de bord](screenshots/02-tableau-de-bord.png)

Le tableau de bord résume votre bibliothèque : nombre de documents, documents en cours de traitement, documents en échec, pages indexées et espace utilisé par rapport à votre quota. La liste **Documents à vérifier** signale les échecs récents avec la cause. Le champ de recherche permet de lancer directement une recherche ; il est aussi présent en haut de chaque page.

# 5. Importer des documents

![Page d'import](screenshots/03-import.png)

## 5.1 Procédure

1. Ouvrez **Importer**.
2. Glissez vos fichiers dans la zone en pointillés, ou cliquez sur **Choisir des fichiers** (sélection multiple possible).
3. Choisissez la **langue du document** et, si vous le souhaitez, un **dossier** (ex. « Cours »).
4. Cliquez sur **Lancer l'import**. Chaque fichier affiche sa progression, puis « Importé — traitement en cours ».
5. Cliquez sur **Ouvrir le document** ou **Voir la bibliothèque** pour suivre le traitement.

## 5.2 Choisir la langue du document

La langue guide la reconnaissance des caractères. Choisissez la langue principale du document ; pour un document mixte français/anglais, choisissez « Français + Anglais ». Une mauvaise langue produit un texte moins fidèle (accents mal reconnus, mots déformés). Les PDF qui contiennent déjà du texte sélectionnable sont lus directement, sans reconnaissance.

## 5.3 Ce qui est accepté ou refusé

| Situation | Résultat | Message affiché |
| --- | --- | --- |
| PDF, PNG, JPG, JPEG dans la limite de taille | Importé | — |
| Autre format (ex. `.exe`, `.docx`) | Refusé | Format non pris en charge |
| Fichier renommé (ex. une image nommée `.pdf`) | Refusé | Le contenu du fichier ne correspond pas à son extension |
| Fichier plus grand que la limite (25 Mo par défaut) | Refusé | Fichier trop volumineux |
| PDF protégé par mot de passe | Refusé | Ce PDF est protégé par un mot de passe |
| Trop de pages (200 par défaut) | Refusé | Ce document dépasse la limite de pages |
| Même fichier déjà importé par vous | Refusé | Ce fichier est déjà présent dans votre bibliothèque |
| Quota de stockage atteint | Refusé | Quota de stockage dépassé |
| PDF ou image endommagé | Importé, puis traité en **échec** | Message explicite dans la bibliothèque (voir 6.3) |

# 6. Suivre le traitement : la bibliothèque

![Bibliothèque](screenshots/04-bibliotheque.png)

## 6.1 Les statuts

| Statut | Signification |
| --- | --- |
| En attente | Le document est dans la file ; le traitement n'a pas commencé |
| En traitement | Extraction en cours ; la progression (pages faites / total) s'affiche |
| Terminé | Le texte est extrait et le document est recherchable |
| Terminé, N avertissements | Terminé, mais N pages sont à vérifier (page vide, peu de texte, confiance faible, page non reconnue) |
| Échec | Le traitement n'a pas abouti ; la cause est affichée et le traitement peut être relancé |

La liste se rafraîchit automatiquement tant que des documents sont en cours de traitement. Un document n'apparaît dans les résultats de recherche qu'une fois **terminé**.

## 6.2 Filtrer, trier, parcourir

Utilisez les champs au-dessus du tableau : nom du fichier, statut, type (PDF/image), dossier, dates d'import et tri (plus récents, nom, taille, problèmes d'abord). Les filtres se combinent ; **Réinitialiser** les retire. La pagination est en bas de liste. Sur téléphone, le tableau devient une liste de fiches.

## 6.3 Documents en échec

![Document en échec](screenshots/08-document-en-echec.png)

Un document en échec affiche la cause en clair et le bouton **Relancer le traitement**.

| Cause affichée | Que faire |
| --- | --- |
| Le PDF est endommagé ou illisible | Ré-exporter le PDF depuis la source, puis le réimporter |
| L'image est endommagée ou illisible | Reprendre ou réexporter l'image |
| La langue OCR demandée n'est pas installée | Choisir une autre langue ou demander à l'administrateur d'installer le paquet de langue |
| Le traitement a été interrompu (redémarrage du service) | Cliquer sur **Relancer le traitement** |
| Le fichier stocké ne correspond plus à son empreinte | Contacter l'administrateur (altération du stockage) ; réimporter le fichier |
| Erreur technique inattendue | Relancer ; si le problème persiste, communiquer l'identifiant de requête à l'administrateur |

# 7. Consulter un document

![Document, page 4, avec les termes recherchés surlignés](screenshots/06-document-page-4.png)

La page d'un document comporte trois zones :

- **Informations** (à gauche) : type, taille, nombre de pages, langue de reconnaissance, date d'import, dossier (modifiable), empreinte SHA-256 ; recherche dans le document ; liste des pages à vérifier.
- **Aperçu du document** (au centre) : le fichier d'origine, affiché par le navigateur et positionné sur la page courante pour les PDF. Si votre navigateur n'affiche pas les PDF intégrés, utilisez **Télécharger l'original**.
- **Texte extrait** (à droite) : le texte de la page courante. Utilisez les flèches ‹ › ou le champ **Aller à la page**.

Sous le titre du texte, des indicateurs précisent la **méthode** (« Texte du PDF » ou « Reconnaissance (OCR) »), la **confiance OCR** (en pourcentage) et, le cas échéant, un avertissement. Une confiance inférieure à 60 % signale un texte pouvant contenir des erreurs : comparez avec l'aperçu.

## 7.1 Chercher dans un seul document

Saisissez un mot dans **Rechercher dans ce document** : les numéros des pages concernées s'affichent sous forme de pastilles ; cliquez sur un numéro pour y aller. Les termes trouvés sont surlignés dans le texte.

## 7.2 Actions

| Bouton | Effet |
| --- | --- |
| Télécharger l'original | Télécharge le fichier tel qu'il a été importé |
| Relancer le traitement | Recalcule le texte (option : forcer l'OCR même si le PDF contient du texte) ; aucun doublon de page n'est créé |
| Supprimer | Supprime **définitivement** le fichier, le texte extrait et les entrées de recherche, après confirmation |
| Modifier le dossier | Change ou retire le dossier du document |

# 8. Rechercher

![Résultats de recherche](screenshots/05-recherche-resultats.png)

Saisissez votre requête dans le champ **Rechercher** (présent sur toutes les pages) puis validez. Chaque résultat indique le **document**, le **numéro de page**, un **extrait** où les termes trouvés sont surlignés, le type, la date et le dossier. Le bouton **Ouvrir à la page N** ouvre le document sur cette page, avec le surlignage.

## 8.1 Syntaxe de recherche

| Vous voulez | Écrivez | Exemple |
| --- | --- | --- |
| Tous les mots (dans la même page) | les mots séparés par un espace | `énergie cinétique` |
| Une expression exacte | entre guillemets | `"coefficient de frottement"` |
| L'un ou l'autre | `OR` en majuscules | `budget OR allocation` |
| Exclure un mot | `-` devant le mot | `énergie -potentielle` |
| Une référence | la référence entière | `DOSSIER-2026-0457` |

Les **accents** et les **majuscules** n'ont pas d'importance (`energie` trouve « énergie »). Les formes d'un mot sont rapprochées en français et en anglais (« budgets » trouve « budget »). Les mots très courants (« le », « de », « the »…) sont ignorés ; une requête qui n'en contient que n'a aucun résultat.

## 8.2 Filtres, tri et pagination

Ouvrez **Filtres et tri** pour restreindre par type, dossier ou période d'import, et pour trier par **pertinence** ou par **date d'import**. Les résultats sont paginés (10 par page).

## 8.3 Aucun résultat

![Recherche sans résultat](screenshots/07-recherche-vide.png)

Une recherche sans résultat n'est pas une erreur. Vérifiez l'orthographe, essayez moins de mots, retirez des filtres et vérifiez que le document est bien au statut « Terminé ». Attention : si l'OCR a mal reconnu un mot du document, la recherche exacte de ce mot échoue ; cherchez alors un mot voisin ou consultez les pages signalées « à vérifier ».

# 9. Utilisation sur téléphone et accessibilité

![Bibliothèque sur téléphone](screenshots/10-mobile-bibliotheque.png)

L'interface s'adapte aux petits écrans. Elle est utilisable au clavier (Tab, Entrée, Échap pour fermer une boîte de dialogue), avec un lien « Aller au contenu principal », des libellés sur tous les champs et des statuts exprimés en texte et pas seulement en couleur.

# 10. Administration

Le menu **Administration** n'apparaît que pour les comptes administrateurs. Un utilisateur standard qui ouvre l'adresse est redirigé vers « Accès refusé ».

> **Confidentialité.** L'administration ne montre jamais le contenu des documents ni leurs noms de fichiers, et un administrateur ne peut pas ouvrir les documents des autres comptes.

## 10.1 Vue d'ensemble

![Administration : vue d'ensemble](screenshots/11-admin-vue-ensemble.png)

Elle affiche le nombre d'utilisateurs actifs, de documents, de pages indexées, le stockage total, la longueur de la file d'attente, la durée médiane et le 95e centile des traitements des 7 derniers jours, les échecs par cause et la liste des échecs récents (identifiant de tâche, identifiant abrégé du document, tentatives, code d'erreur).

## 10.2 Utilisateurs

![Administration : utilisateurs](screenshots/12-admin-utilisateurs.png)

Pour chaque compte : rôle (utilisateur ou administrateur), état, nombre de documents, stockage utilisé, **quota** individuel (laisser vide pour le quota par défaut) et dernière connexion. Le bouton **Désactiver** bloque immédiatement le compte : ses sessions ouvertes sont fermées. Garde-fous : vous ne pouvez pas modifier votre propre rôle ni votre propre état, ni retirer le dernier administrateur actif.

## 10.3 Paramètres

![Administration : paramètres](screenshots/13-admin-parametres.png)

Taille maximale d'un fichier, nombre maximal de pages, quota par défaut, durée de conservation (0 = illimitée), langues OCR autorisées et langue par défaut. Les changements s'appliquent aux imports suivants. Si vous augmentez la taille maximale, augmentez aussi `client_max_body_size` dans `frontend/nginx.conf`. La purge selon la durée de conservation s'exécute avec `docker compose exec api python -m app.cli purge-expired` (à planifier).

## 10.4 Journal d'audit

![Administration : journal d'audit](screenshots/14-admin-audit.png)

Le journal liste les événements importants : connexions et échecs de connexion (l'adresse n'est pas enregistrée en clair), imports, traitements terminés ou en échec, relances, suppressions, changements de paramètres et de comptes. Il ne contient jamais le texte des documents. Filtrez par type d'événement.

## 10.5 Commandes d'exploitation

| Besoin | Commande |
| --- | --- |
| Diagnostic de l'installation | `docker compose exec api python -m app.cli check` |
| Créer ou promouvoir un administrateur | `docker compose exec api python -m app.cli create-admin --email … --password …` |
| Reprendre les tâches interrompues | `docker compose exec api python -m app.cli recover-jobs` |
| Purger les documents expirés | `docker compose exec api python -m app.cli purge-expired` |
| Sauvegarder | `./scripts/backup.sh ./backups` |
| Restaurer | `./scripts/restore.sh <fichier.sql.gz> <fichier-fichiers.tar.gz>` |

# 11. Vos données et leur protection

- Vos documents ne sont visibles que de vous : un autre compte reçoit « Document introuvable », même avec l'adresse exacte.
- Les fichiers sont stockés sous des noms aléatoires, hors du répertoire public du serveur.
- La suppression d'un document retire le fichier, le texte et les résultats de recherche.
- Les journaux techniques ne contiennent ni le texte extrait, ni vos termes de recherche, ni les mots de passe.
- Après plusieurs tentatives de connexion échouées en peu de temps, l'application répond « Trop de requêtes » : patientez une minute.

# 12. Dépannage

| Message ou symptôme | Cause probable | Action |
| --- | --- | --- |
| « Authentification requise » / « Votre session a expiré » | Session terminée | Se reconnecter |
| « Requête refusée (protection CSRF) » | Page restée ouverte trop longtemps ou plusieurs onglets | Recharger la page |
| « Trop de requêtes » | Trop d'actions rapprochées | Attendre quelques instants |
| Un document reste « En attente » | Le worker est arrêté | Demander à l'administrateur de vérifier le service `worker` |
| Aperçu PDF vide | Le navigateur n'affiche pas les PDF intégrés | Utiliser « Télécharger l'original » ; le texte reste lisible |
| Texte extrait approximatif | Scan de faible qualité ou mauvaise langue | Rescanner à 300 dpi, vérifier la langue, utiliser « Relancer le traitement » |
| Un mot connu n'est pas trouvé | Erreur de reconnaissance sur ce mot, ou document pas encore terminé | Chercher un mot voisin ; contrôler le statut |
| « Impossible de joindre le serveur » | Connexion ou service indisponible | Vérifier la connexion, puis réessayer |

# 13. Conseils pour de bons résultats

- Scannez à **300 dpi** minimum, pages bien droites, bon contraste, sans ombre.
- Préférez un PDF produit par un traitement de texte à un scan lorsque vous disposez du fichier d'origine : le texte est alors exact.
- Rangez les documents dans des **dossiers** dès l'import ; cela facilite les filtres.
- Surveillez les pages marquées « à vérifier » après un traitement : ce sont celles dont le texte est le moins fiable.

# Annexe A. Documents de démonstration

Les fichiers du dossier `sample-data/` sont **fictifs** (domaine public, CC0). Ils servent à tester chaque fonction.

| Fichier | Contenu | À essayer |
| --- | --- | --- |
| `cours-physique-texte.pdf` | PDF de 5 pages avec texte sélectionnable | Import rapide (aucune reconnaissance) ; recherche « énergie cinétique » |
| `cours-physique-scan.pdf` | PDF de 4 pages composé uniquement d'images | Statut de traitement ; recherche `"coefficient de frottement"` : page 4 |
| `courrier-administratif.png` | Courrier en français | Recherche `DOSSIER-2026-0457` |
| `annual-report-en.jpg` | Rapport en anglais | Langue « Anglais » ; recherche « budget allocation » |
| `fichier-corrompu.pdf` | PDF volontairement endommagé | Statut « Échec », message, relance |

# Annexe B. Scénario de démonstration en cinq minutes

1. Connectez-vous avec le compte de démonstration ; ouvrez la bibliothèque.
2. Importez `cours-physique-scan.pdf` (un compte neuf, car le compte de démonstration le contient déjà) : observez le statut puis la fin du traitement.
3. Ouvrez le document : constatez que le PDF d'origine n'a pas de texte sélectionnable, alors que le texte extrait est disponible page par page, avec la confiance OCR.
4. Recherchez `"coefficient de frottement"` : le résultat indique la page 4 avec l'extrait surligné ; cliquez sur **Ouvrir à la page 4**.
5. Ouvrez `fichier-corrompu.pdf` : l'échec est expliqué et le traitement est relançable.
6. Connectez-vous avec un autre compte et ouvrez l'adresse du document précédent : « Document introuvable ».
7. Basculez l'interface en anglais avec **EN** : tous les écrans, y compris les messages d'erreur, changent immédiatement.
