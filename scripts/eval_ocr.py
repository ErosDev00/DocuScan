"""Évaluation de l'OCR sur un corpus SYNTHÉTIQUE annoté (texte de référence connu).

Mesure le taux d'erreur par caractère (CER) et par mot (WER) selon la dégradation de l'image.
Limite : ce sont des pages générées par ordinateur, plus propres que de vrais scans. Pour fixer un seuil
d'acceptation fiable, remplacez ce corpus par vos propres documents annotés (voir docs/performance.md).
Usage : cd backend && python ../scripts/eval_ocr.py
"""

from __future__ import annotations

import os
import re
import sys
import time

sys.path.insert(0, os.getcwd())
from app.devtools.samples import COURRIER_FR, COURS_PHYSIQUE, REPORT_EN, render_page_image  # noqa: E402
from app.ocr.engine import recognize  # noqa: E402
from app.ocr.text import normalize_text  # noqa: E402


def edit_distance(a: list, b: list) -> int:
    prev = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        cur = [i]
        for j, y in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (x != y)))
        prev = cur
    return prev[-1]


def squash(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


VARIANTS = {
    "propre": {},
    "petite police": {"font_size": 22},
    "légèrement penchée (2°)": {"rotate": 2.0},
    "tournée de 90°": {"rotate": 90.0},
    "floue": {"blur": 1.3},
    "faible contraste": {"contrast": 0.45},
    "bruitée": {"noise": 0.012},
}
SAMPLES = [("fra", COURS_PHYSIQUE[2]), ("fra", COURRIER_FR[0]), ("eng", REPORT_EN[0])]


def main() -> int:
    print(f"{'Variante':28} {'CER':>7} {'WER':>7} {'Confiance moy.':>15}")
    for name, opts in VARIANTS.items():
        cer, wer, conf, n = 0.0, 0.0, 0.0, 0
        for lang, truth in SAMPLES:
            img = render_page_image(truth, size=(1240, 1754), **{"font_size": 28, **opts})  # type: ignore[arg-type]
            res = recognize(img, lang, timeout=120, auto_rotate=True)
            ref, hyp = squash(truth), squash(normalize_text(res.text))
            cer += edit_distance(list(ref), list(hyp)) / max(len(ref), 1)
            wer += edit_distance(ref.split(), hyp.split()) / max(len(ref.split()), 1)
            conf += res.confidence or 0
            n += 1
        print(f"{name:28} {cer/n*100:6.1f}% {wer/n*100:6.1f}% {conf/n:14.1f}")
    return 0


if __name__ == "__main__":
    t0 = time.time()
    code = main()
    print(f"Durée : {time.time()-t0:.0f} s ({os.cpu_count()} CPU)")
    raise SystemExit(code)
