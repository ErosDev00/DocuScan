# Documents de démonstration

Documents **fictifs**, générés par `python -m app.cli generate-samples` (voir `backend/app/devtools/samples.py`).
Les textes sont inventés pour ce projet et placés dans le domaine public (CC0) : aucune donnée personnelle.

| Fichier | Contenu | Usage dans la démonstration |
| --- | --- | --- |
| cours-physique-texte.pdf | PDF natif de 5 pages (texte sélectionnable) | Extraction directe, sans OCR |
| cours-physique-scan.pdf | PDF de 4 pages composé uniquement d'images | OCR ; recherche de « coefficient de frottement » (page 4) |
| courrier-administratif.png | Courrier en français (image) | OCR d'une image, recherche de « DOSSIER-2026-0457 » |
| annual-report-en.jpg | Rapport en anglais (image) | OCR en anglais, recherche de « budget allocation » |
| fichier-corrompu.pdf | PDF volontairement endommagé | État d'erreur et relance |
