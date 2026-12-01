# Mesures de performance et de qualité OCR

> **Ces mesures portent sur des données synthétiques et sur le matériel de réalisation (1 CPU, 4 Go de RAM, PostgreSQL local).**
> Elles donnent un ordre de grandeur reproductible, pas une garantie sur vos documents ni sur votre serveur.

## Recherche — 10 000 pages

`python scripts/bench_search.py --pages 10000 --queries 300` (200 documents de 20 pages, 300 mots par page, environ 3 millions de mots,
vocabulaire FR/EN de type Zipf ; requêtes : mots simples, deux mots, expressions exactes, OR, exclusions ; extraits `ts_headline` inclus).

| Indicateur | Mesure | Cible du cahier des charges |
| --- | --- | --- |
| Indexation du corpus (insertion + index GIN) | 13,7 s | — |
| Latence médiane | 67 ms | — |
| **Latence P95** | **109 ms** | ≤ 2 s |
| Latence P99 | 142 ms | — |

La mesure porte sur le service de recherche (requête SQL + extraits), sans le réseau ni le rendu de l'interface.

## Qualité OCR — corpus synthétique annoté

`python scripts/eval_ocr.py` : 3 pages de référence (2 en français, 1 en anglais) rendues à partir d'un texte connu, avec dégradations ;
taux d'erreur par caractère (CER) et par mot (WER), Tesseract 5, redressement automatique activé.

| Variante | CER | WER | Confiance moyenne |
| --- | --- | --- | --- |
| Propre | 0,2 % | 1,8 % | 95,2 |
| Petite police | 0,1 % | 1,0 % | 95,3 |
| Légèrement penchée (2°) | 0,1 % | 1,3 % | 94,8 |
| Tournée de 90° | 0,2 % | 1,8 % | 95,2 |
| Floue | 0,1 % | 1,3 % | 95,3 |
| Faible contraste | 0,2 % | 1,8 % | 95,1 |
| Bruitée | 2,7 % | 21,7 % | 84,1 |

**Interprétation honnête.** Ce sont des pages générées par ordinateur, avec une police propre : bien plus faciles que de vrais scans
(écriture imprimée ancienne, photocopies, photos de téléphone). Les taux réels seront plus élevés. La variante « bruitée » montre
déjà la sensibilité de l'OCR à la qualité d'image, et la confiance moyenne chute (84 contre 95), ce qui justifie l'avertissement
de faible confiance (seuil 60) affiché par page. **Pour fixer un seuil d'acceptation, constituez un corpus de 30 à 50 pages réelles
annotées** (texte de référence saisi à la main) et réutilisez `scripts/eval_ocr.py` en remplaçant les pages générées.

## Traitement (observations ponctuelles)

PDF scanné de 2 pages (150–200 dpi) : environ 3 s de bout en bout via le worker RQ ; PDF scanné de 4 pages : environ 10 s dans la suite de
tests ; PDF natif de 5 pages : moins d'une seconde. Un OCR de page complète prend de quelques secondes (1 CPU) ; la capacité réelle
dépendra du nombre de cœurs et de `OCR_DPI`. Aucune mesure de charge concurrente n'a été réalisée.
