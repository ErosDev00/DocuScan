"""Vérification de bout en bout avec Redis + worker RQ réels (hors tests unitaires).

1) Import via l'API, traitement par un worker RQ séparé, statut final.
2) Arrêt brutal du worker (kill -9) pendant un traitement, redémarrage, reprise automatique.

Prérequis : PostgreSQL et Redis démarrés, migrations appliquées.
Usage : cd backend && python ../scripts/rq_integration_check.py
"""

from __future__ import annotations

import os
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx

ENV = {**os.environ, "QUEUE_MODE": "rq", "ENV": "dev", "STALE_JOB_SECONDS": "6", "RATE_LIMIT_ENABLED": "false",
       "QUEUE_NAME": "docuscan-check", "OCR_AUTO_ROTATE": "false", "ADMIN_EMAIL": "", "ADMIN_PASSWORD": ""}
BASE = "http://127.0.0.1:8123/api/v1"
PW = "Check-Passw0rd-1"


def start(cmd: list[str]) -> subprocess.Popen:
    return subprocess.Popen(cmd, env=ENV, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)


def wait_status(c: httpx.Client, doc_id: str, wanted: set[str], timeout: int = 120):
    t0 = time.time()
    while time.time() - t0 < timeout:
        s = c.get(f"{BASE}/documents/{doc_id}/status").json()
        if s["status"] in wanted:
            return s
        time.sleep(0.5)
    raise SystemExit(f"Délai dépassé ; dernier statut : {s}")


def main() -> int:
    sys.path.insert(0, ".")
    from app.devtools.samples import COURS_PHYSIQUE, make_scanned_pdf

    work = Path(tempfile.mkdtemp())
    api = start([sys.executable, "-m", "uvicorn", "app.main:app", "--port", "8123"])
    worker = start([sys.executable, "-m", "app.workers.run"])
    try:
        time.sleep(4)
        c = httpx.Client(headers={"Accept-Language": "fr"}, timeout=30)
        email = f"check{int(time.time())}@example.org"
        r = c.post(f"{BASE}/auth/register", json={"email": email, "password": PW})
        r.raise_for_status()
        c.headers["X-CSRF-Token"] = r.json()["csrf_token"]

        pdf1 = make_scanned_pdf(work / "a.pdf", COURS_PHYSIQUE[:2], size=(1240, 1754), font_size=28)
        t0 = time.time()
        doc = c.post(f"{BASE}/documents", files={"file": ("a.pdf", pdf1.read_bytes())}, data={"language": "fra"}).json()
        assert doc["status"] == "pending", doc
        final = wait_status(c, doc["id"], {"completed", "failed"})
        print(f"[1] Traitement via worker RQ : statut={final['status']} en {time.time()-t0:.1f}s, "
              f"pages={final['progress']}")
        assert final["status"] == "completed"
        hits = c.get(f"{BASE}/search", params={"q": "inertie"}).json()
        print(f"    recherche « inertie » : {hits['total']} résultat(s)")
        assert hits["total"] >= 1

        pdf2 = make_scanned_pdf(work / "b.pdf", COURS_PHYSIQUE[:4] * 2, size=(1240, 1754), font_size=28)
        doc2 = c.post(f"{BASE}/documents", files={"file": ("b.pdf", pdf2.read_bytes())}, data={"language": "fra"}).json()
        t0 = time.time()
        while time.time() - t0 < 60:
            s = c.get(f"{BASE}/documents/{doc2['id']}/status").json()
            if s["status"] == "processing" and s["progress"]["pages_done"] >= 1:
                break
            time.sleep(0.3)
        print(f"[2] Traitement en cours (pages faites : {s['progress']['pages_done']}/{s['progress']['page_count']}) "
              "-> kill -9 du worker")
        # RQ place le processus qui exécute la tâche dans sa propre session : on tue donc aussi ce processus
        # (comme le ferait l'arrêt brutal d'un conteneur).
        subprocess.run(["pkill", "-9", "-f", "[a]pp.workers.run"], check=False)
        worker.wait()
        time.sleep(8)  # dépasse STALE_JOB_SECONDS (6 s)
        worker = start([sys.executable, "-m", "app.workers.run"])
        final2 = wait_status(c, doc2["id"], {"completed", "failed"}, timeout=240)
        print(f"    après redémarrage : statut={final2['status']}, tentatives={final2['attempts']}, "
              f"pages={final2['progress']}")
        assert final2["status"] == "completed" and final2["attempts"] >= 2
        pages = c.get(f"{BASE}/documents/{doc2['id']}/pages").json()
        assert [p["page_number"] for p in pages] == list(range(1, 9)), "pages dupliquées ou manquantes"
        print("    pages 1..8 présentes, sans doublon : OK")
        print("RÉSULTAT : OK")
        return 0
    finally:
        for p in (api, worker):
            try:
                os.killpg(p.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass


if __name__ == "__main__":
    raise SystemExit(main())
