"""Moteur OCR (Tesseract via pytesseract) et prétraitement d'image."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

import pytesseract
from PIL import Image, ImageOps
from pytesseract import Output

from app.ocr.errors import PermanentJobError


@lru_cache(maxsize=1)
def installed_languages() -> frozenset[str]:
    """Langues Tesseract installées (hors 'osd', qui sert à détecter l'orientation)."""
    try:
        return frozenset(x for x in pytesseract.get_languages(config="") if x != "osd")
    except Exception:  # Tesseract absent ou inutilisable
        return frozenset()


def split_languages(lang: str) -> list[str]:
    return [x for x in lang.split("+") if x]


def ensure_languages(lang: str) -> None:
    missing = [x for x in split_languages(lang) if x not in installed_languages()]
    if not split_languages(lang) or missing:
        raise PermanentJobError("OCR_LANGUAGE_UNAVAILABLE", ",".join(missing)[:100])


@dataclass
class OcrResult:
    text: str
    confidence: float | None  # moyenne des confiances de mots, de 0 à 100
    rotation: int = 0


def preprocess(image: Image.Image) -> Image.Image:
    """Orientation EXIF, niveaux de gris, amélioration du contraste, agrandissement des petites images."""
    image = ImageOps.exif_transpose(image) or image
    if image.mode not in ("L", "RGB"):
        image = image.convert("RGB")
    image = image.convert("L")
    smallest = min(image.size)
    if smallest < 700:
        factor = min(3.0, 1000 / max(smallest, 1))
        image = image.resize((int(image.width * factor), int(image.height * factor)), Image.LANCZOS)
    return ImageOps.autocontrast(image, cutoff=1)


def detect_rotation(image: Image.Image) -> int:
    """Rotation (en degrés, sens horaire) à appliquer pour redresser la page ; 0 si indéterminée."""
    try:
        probe = image.copy()
        probe.thumbnail((1400, 1400))
        osd = pytesseract.image_to_osd(probe, output_type=Output.DICT, timeout=30)
        rotate = int(osd.get("rotate", 0))
        confidence = float(osd.get("orientation_conf", 0))
        return rotate if rotate in (90, 180, 270) and confidence >= 2.0 else 0
    except Exception:  # trop peu de texte pour décider : on laisse la page telle quelle
        return 0


def recognize(image: Image.Image, lang: str, *, timeout: int, auto_rotate: bool = True) -> OcrResult:
    image = preprocess(image)
    rotation = detect_rotation(image) if auto_rotate else 0
    if rotation:
        image = image.rotate(-rotation, expand=True, fillcolor=255)
    data = pytesseract.image_to_data(image, lang=lang, output_type=Output.DICT, timeout=timeout)

    lines: dict[tuple[int, int, int], list[str]] = {}
    confs: list[float] = []
    for i, raw in enumerate(data["text"]):
        word = (raw or "").strip()
        try:
            conf = float(data["conf"][i])
        except (TypeError, ValueError):
            continue
        if not word or conf < 0:
            continue
        key = (data["block_num"][i], data["par_num"][i], data["line_num"][i])
        lines.setdefault(key, []).append(word)
        confs.append(conf)

    out: list[str] = []
    previous: tuple[int, int] | None = None
    for (block, par, _line), words in lines.items():
        if previous is not None and previous != (block, par):
            out.append("")  # ligne vide entre deux paragraphes
        out.append(" ".join(words))
        previous = (block, par)
    confidence = round(sum(confs) / len(confs), 1) if confs else None
    return OcrResult(text="\n".join(out), confidence=confidence, rotation=rotation)
