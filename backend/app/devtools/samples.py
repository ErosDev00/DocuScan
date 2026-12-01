"""Génération de documents de démonstration FICTIFS (cahier des charges : jeu de documents libres de droits).

Tous les textes sont inventés pour ce projet et placés dans le domaine public (CC0).
Utilisé par la CLI (`seed-demo`, `generate-samples`), par les tests et par les scripts de mesure.
"""

from __future__ import annotations

import io
import random
import textwrap
from pathlib import Path

import pymupdf
from PIL import Image, ImageDraw, ImageFilter, ImageFont

FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/TTF/DejaVuSans.ttf",
    "/Library/Fonts/Arial.ttf",
    "C:/Windows/Fonts/arial.ttf",
]

COURS_PHYSIQUE = [
    "Chapitre 1 - Cinématique du point matériel\n\n"
    "La cinématique décrit le mouvement d'un point sans s'occuper des causes. La position est repérée dans un "
    "référentiel. La vitesse moyenne est le rapport entre la distance parcourue et la durée du trajet. "
    "Un mouvement rectiligne uniforme est un mouvement à vitesse constante.\n\n"
    "Exemple : un cycliste parcourt douze kilomètres en vingt minutes.",
    "Chapitre 2 - Dynamique et lois de Newton\n\n"
    "Le principe d'inertie affirme qu'un objet isolé conserve son mouvement. La deuxième loi relie la somme des "
    "forces à l'accélération et à la masse. La troisième loi décrit les actions réciproques entre deux corps.\n\n"
    "Exercice : calculer l'accélération d'une caisse de dix kilogrammes poussée par une force de vingt newtons.",
    "Chapitre 3 - Travail et énergie\n\n"
    "L'énergie cinétique d'un solide dépend de sa masse et du carré de sa vitesse. Le théorème de l'énergie "
    "cinétique indique que la variation d'énergie est égale au travail des forces. L'énergie potentielle de "
    "pesanteur augmente avec l'altitude.\n\n"
    "Remarque : l'unité de l'énergie est le joule.",
    "Chapitre 4 - Frottements\n\n"
    "Sur un plan incliné, le coefficient de frottement détermine l'angle limite de glissement. La force de "
    "frottement solide est proportionnelle à la réaction normale du support. Le laboratoire a mesuré un "
    "coefficient de frottement de zéro virgule quarante pour le bois sur le métal.\n\n"
    "Conclusion : les frottements dissipent de l'énergie sous forme de chaleur.",
    "Chapitre 5 - Exercices de révision\n\n"
    "Exercice 1 : une balle est lancée verticalement avec une vitesse de douze mètres par seconde. "
    "Déterminer la hauteur maximale atteinte.\n\n"
    "Exercice 2 : un chariot descend une pente sans frottement. Calculer sa vitesse en bas de la pente.",
]

COURRIER_FR = [
    "Mairie de Sainte-Rose - Service des archives\n\n"
    "Objet : demande de copie d'un acte\n"
    "Référence du dossier : DOSSIER-2026-0457\n\n"
    "Madame, Monsieur,\n\n"
    "Nous accusons réception de votre demande du douze mars deux mille vingt-six. Votre dossier a été "
    "enregistré sous le numéro indiqué en référence. Le délai de traitement est de quinze jours ouvrés.\n\n"
    "Veuillez agréer, Madame, Monsieur, nos salutations distinguées.\n\n"
    "Le chef du service des archives"
]

REPORT_EN = [
    "Library Digitisation Project - Annual Report 2026\n\n"
    "Summary: the project scanned twelve thousand pages during the year. The budget allocation for the "
    "second semester was approved by the steering committee. Staff training on the new scanners was "
    "completed in September.\n\n"
    "Next steps: extend the archive room and recruit two part-time technicians."
]


def find_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for candidate in FONT_CANDIDATES:
        if Path(candidate).exists():
            return ImageFont.truetype(candidate, size)
    return ImageFont.load_default()


def render_page_image(
    text: str, *, size: tuple[int, int] = (1654, 2339), font_size: int = 34, rotate: float = 0.0,
    blur: float = 0.0, contrast: float = 1.0, noise: float = 0.0, seed: int = 7, columns: int = 1,
) -> Image.Image:
    """Simule une page scannée : texte noir sur fond blanc, avec options de dégradation."""
    img = Image.new("L", size, 255)
    draw = ImageDraw.Draw(img)
    font = find_font(font_size)
    margin = 130
    col_w = (size[0] - 2 * margin) // columns
    chars_per_line = max(20, int(col_w / (font_size * 0.60)))
    lines: list[str] = []
    for para in text.split("\n"):
        lines.extend(textwrap.wrap(para, chars_per_line) or [""])
    per_col = max(1, (size[1] - 2 * margin) // int(font_size * 1.55))
    for i, line in enumerate(lines):
        col, row = divmod(i, per_col)
        if col >= columns:
            break
        draw.text((margin + col * col_w, margin + row * int(font_size * 1.55)), line, fill=0, font=font)
    if contrast != 1.0:
        img = Image.eval(img, lambda v: int(255 - (255 - v) * contrast))  # texte plus pâle = faible contraste
    if blur:
        img = img.filter(ImageFilter.GaussianBlur(blur))
    if noise:
        rnd = random.Random(seed)
        px = img.load()
        for _ in range(int(size[0] * size[1] * noise)):
            x, y = rnd.randrange(size[0]), rnd.randrange(size[1])
            px[x, y] = rnd.choice((0, 255))
    if rotate:
        img = img.rotate(rotate, expand=True, fillcolor=255)
    return img


def make_text_pdf(path: Path, pages: list[str]) -> Path:
    """PDF « natif » : le texte est sélectionnable (couche texte présente)."""
    doc = pymupdf.open()
    for text in pages:
        page = doc.new_page(width=595, height=842)
        page.insert_textbox(pymupdf.Rect(60, 70, 535, 780), text, fontsize=12, fontname="helv", lineheight=1.4)
    doc.save(path)
    doc.close()
    return path


def make_scanned_pdf(path: Path, pages: list[str], **render: float) -> Path:
    """PDF « scanné » : uniquement des images, aucune couche de texte (le texte n'est pas sélectionnable)."""
    doc = pymupdf.open()
    for text in pages:
        img = render_page_image(text, **render)  # type: ignore[arg-type]
        buf = io.BytesIO()
        img.convert("L").save(buf, format="JPEG", quality=80)
        page = doc.new_page(width=595, height=842)
        page.insert_image(page.rect, stream=buf.getvalue())
    doc.save(path)
    doc.close()
    return path


def make_image(path: Path, text: str, **render: float) -> Path:
    img = render_page_image(text, **render)  # type: ignore[arg-type]
    if path.suffix.lower() in (".jpg", ".jpeg"):
        img.convert("RGB").save(path, quality=88)
    else:
        img.save(path)
    return path


def make_corrupted_pdf(path: Path, source: Path) -> Path:
    """PDF tronqué : en-tête valide mais contenu inutilisable."""
    data = source.read_bytes()
    path.write_bytes(data[:80] + b"\x00" * 40)
    return path


README = """# Documents de démonstration

Documents **fictifs**, générés par `python -m app.cli generate-samples` (voir `backend/app/devtools/samples.py`).
Les textes sont inventés pour ce projet et placés dans le domaine public (CC0) : aucune donnée personnelle.

| Fichier | Contenu | Usage dans la démonstration |
| --- | --- | --- |
| cours-physique-texte.pdf | PDF natif de 5 pages (texte sélectionnable) | Extraction directe, sans OCR |
| cours-physique-scan.pdf | PDF de 4 pages composé uniquement d'images | OCR ; recherche de « coefficient de frottement » (page 4) |
| courrier-administratif.png | Courrier en français (image) | OCR d'une image, recherche de « DOSSIER-2026-0457 » |
| annual-report-en.jpg | Rapport en anglais (image) | OCR en anglais, recherche de « budget allocation » |
| fichier-corrompu.pdf | PDF volontairement endommagé | État d'erreur et relance |
"""


def generate_all(out_dir: Path) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    files = [
        make_text_pdf(out_dir / "cours-physique-texte.pdf", COURS_PHYSIQUE),
        make_scanned_pdf(out_dir / "cours-physique-scan.pdf", COURS_PHYSIQUE[:4]),
        make_image(out_dir / "courrier-administratif.png", COURRIER_FR[0], size=(1240, 1754), font_size=30),
        make_image(out_dir / "annual-report-en.jpg", REPORT_EN[0], size=(1240, 1754), font_size=30),
    ]
    files.append(make_corrupted_pdf(out_dir / "fichier-corrompu.pdf", files[0]))
    (out_dir / "README.md").write_text(README, encoding="utf-8")
    return files


__all__ = ["generate_all", "make_text_pdf", "make_scanned_pdf", "make_image", "render_page_image"]
