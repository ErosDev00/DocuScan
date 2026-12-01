"""Mesure de la latence de recherche sur un corpus SYNTHÉTIQUE (10 000 pages par défaut).

Les textes sont générés aléatoirement (vocabulaire FR/EN, distribution de type Zipf) : les résultats donnent un
ordre de grandeur sur le matériel utilisé, pas une garantie sur vos documents réels.
Usage : cd backend && python ../scripts/bench_search.py --pages 10000 --queries 300
La base cible (BENCH_DATABASE_URL) doit exister et être vide ; les migrations sont appliquées automatiquement.
"""

from __future__ import annotations

import argparse
import os
import platform
import random
import statistics
import subprocess
import sys
import time
import uuid

BASE_WORDS = (
    "énergie cinétique frottement vitesse accélération masse force travail potentielle solide plan incliné laboratoire "
    "mesure résultat chapitre exercice conclusion rapport budget allocation projet équipe archive dossier courrier "
    "service mairie délai traitement demande acte document numérisation lecteur formation personnel semestre comité "
    "energy kinetic friction speed acceleration mass force work potential solid inclined laboratory measure result "
    "chapter exercise summary report project team archive file letter service council deadline request record scan "
    "reader training staff committee training library digitisation steering scanners technicians recruit extend room"
).split()


def make_vocab(n: int, rnd: random.Random) -> list[str]:
    vocab = list(BASE_WORDS)
    while len(vocab) < n:
        vocab.append("".join(rnd.choice("abcdefghijklmnoprstuvz") for _ in range(rnd.randint(4, 10))))
    return vocab


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pages", type=int, default=10_000)
    ap.add_argument("--queries", type=int, default=300)
    ap.add_argument("--words-per-page", type=int, default=300)
    args = ap.parse_args()
    url = os.environ.get("BENCH_DATABASE_URL", "postgresql+psycopg://docuscan:docuscan@localhost:5432/docuscan_bench")
    os.environ["DATABASE_URL"] = url
    sys.path.insert(0, os.getcwd())
    subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], check=True, capture_output=True)

    from sqlalchemy import text

    from app.db.session import get_engine, new_session
    from app.search.service import PostgresFullTextSearch, SearchFilters

    rnd = random.Random(42)
    vocab = make_vocab(4000, rnd)
    weights = [1 / (i + 1) for i in range(len(vocab))]  # Zipf : quelques mots très fréquents
    engine = get_engine()
    with engine.begin() as c:
        c.execute(text("TRUNCATE users, documents RESTART IDENTITY CASCADE"))
        uid = c.execute(text("INSERT INTO users(email,password_hash,role) VALUES ('bench@x.org','x','user') RETURNING id")).scalar()
        docs = args.pages // 20
        doc_ids = [str(uuid.uuid4()) for _ in range(docs)]
        for i, d in enumerate(doc_ids):
            c.execute(text("INSERT INTO documents(id,owner_id,filename,mime_type,size_bytes,sha256,storage_key,status,language,page_count,pages_done) "
                           "VALUES (:i,:o,:f,'application/pdf',1000,:s,:k,'completed','fra',20,20)"),
                      {"i": d, "o": uid, "f": f"bench-{i}.pdf", "s": f"{i:064d}", "k": f"k{i:030d}"})
    t0 = time.time()
    batch: list[dict] = []
    with engine.begin() as c:
        for n in range(args.pages):
            words = rnd.choices(vocab, weights, k=args.words_per_page)
            batch.append({"d": doc_ids[n // 20], "p": n % 20 + 1, "t": " ".join(words)})
            if len(batch) == 500:
                c.execute(text("INSERT INTO page_texts(document_id,page_number,extracted_text,method) VALUES (:d,:p,:t,'ocr')"), batch)
                batch = []
        if batch:
            c.execute(text("INSERT INTO page_texts(document_id,page_number,extracted_text,method) VALUES (:d,:p,:t,'ocr')"), batch)
    with engine.begin() as c:
        c.execute(text("ANALYZE page_texts"))
    print(f"Corpus : {args.pages} pages, ~{args.pages*args.words_per_page/1e6:.1f} M de mots, indexé en {time.time()-t0:.1f} s")

    backend = PostgresFullTextSearch()
    pool = [f"{rnd.choice(vocab[:600])}", f"{rnd.choice(vocab[:600])} {rnd.choice(vocab[:600])}",
            f'"{rnd.choice(vocab[:100])} {rnd.choice(vocab[:100])}"', f"{rnd.choice(vocab[:300])} OR {rnd.choice(vocab[:300])}",
            f"{rnd.choice(vocab[:200])} -{rnd.choice(vocab[:50])}"]
    timings: list[float] = []
    with new_session() as db:
        for _ in range(5):
            backend.search(db, owner_id=uid, query="énergie", filters=SearchFilters(), sort="relevance", page=1, size=10)
        for i in range(args.queries):
            q = rnd.choice(pool) if i % 3 == 0 else f"{rnd.choice(vocab[:800])} {rnd.choice(vocab[:800])}"
            s = time.perf_counter()
            backend.search(db, owner_id=uid, query=q, filters=SearchFilters(), sort="relevance", page=1, size=10)
            timings.append((time.perf_counter() - s) * 1000)
    timings.sort()
    pct = lambda p: timings[min(len(timings) - 1, int(len(timings) * p))]  # noqa: E731
    print(f"Requêtes : {len(timings)} | médiane {statistics.median(timings):.0f} ms | P95 {pct(0.95):.0f} ms | "
          f"P99 {pct(0.99):.0f} ms | max {timings[-1]:.0f} ms")
    print(f"Machine : {platform.processor() or platform.machine()}, {os.cpu_count()} CPU, PostgreSQL local")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
