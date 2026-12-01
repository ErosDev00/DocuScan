"""Recherche plein texte (PostgreSQL FTS), derrière une interface remplaçable (ex. OpenSearch)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from sqlalchemy import text
from sqlalchemy.orm import Session

MARK_START, MARK_END = "\u0002", "\u0003"  # marqueurs de surlignage : jamais du HTML
_MARKED = re.compile(f"{MARK_START}(.+?){MARK_END}", re.S)


@dataclass
class SearchFilters:
    doc_type: str | None = None  # pdf | image
    date_from: datetime | None = None
    date_to: datetime | None = None
    folder: str | None = None
    document_id: str | None = None


@dataclass
class Hit:
    document_id: str
    filename: str
    page_number: int
    snippet: str
    matched_terms: list[str]
    score: float
    created_at: datetime
    folder: str | None
    mime_type: str


@dataclass
class SearchResult:
    total: int
    hits: list[Hit]


class SearchBackend(Protocol):
    def search(self, db: Session, *, owner_id: int, query: str, filters: SearchFilters, sort: str,
               page: int, size: int) -> SearchResult: ...


def extract_terms(snippet: str) -> list[str]:
    seen: list[str] = []
    for m in _MARKED.findall(snippet):
        t = m.strip().lower()
        if t and t not in seen:
            seen.append(t)
    return seen[:20]


_HEADLINE = (
    f"StartSel={MARK_START}, StopSel={MARK_END}, MaxFragments=2, MaxWords=34, MinWords=12, "
    'ShortWord=2, FragmentDelimiter=" … "'
)

_SORTS = {
    "relevance": "score DESC, d.created_at DESC, p.document_id, p.page_number",
    "date": "d.created_at DESC, p.document_id, p.page_number",
}


class PostgresFullTextSearch:
    """Index bilingue (FR+EN, accents ignorés) ; la requête accepte "phrases", OR et -exclusions.

    Les permissions sont appliquées DANS la requête (d.owner_id = :uid) : aucun extrait d'un document
    d'un autre utilisateur ne peut être lu, même par erreur de présentation."""

    def search(self, db: Session, *, owner_id: int, query: str, filters: SearchFilters, sort: str,
               page: int, size: int) -> SearchResult:
        where = ["d.owner_id = :uid", "d.status = 'completed'",
                 "numnode(q.qfr) > 0 AND numnode(q.qen) > 0",  # requête composée uniquement de mots vides : aucun résultat
                 "(p.search_vector @@ q.qfr OR p.search_vector @@ q.qen)"]
        params: dict = {"uid": owner_id, "q": query, "limit": size, "offset": (page - 1) * size,
                        "hl": _HEADLINE}
        if filters.doc_type == "pdf":
            where.append("d.mime_type = 'application/pdf'")
        elif filters.doc_type == "image":
            where.append("d.mime_type LIKE 'image/%'")
        if filters.date_from:
            where.append("d.created_at >= :date_from")
            params["date_from"] = filters.date_from
        if filters.date_to:
            where.append("d.created_at <= :date_to")
            params["date_to"] = filters.date_to
        if filters.folder:
            where.append("d.folder = :folder")
            params["folder"] = filters.folder
        if filters.document_id:
            where.append("d.id = :doc_id")
            params["doc_id"] = filters.document_id
        order = _SORTS.get(sort, _SORTS["relevance"])  # liste blanche : aucune valeur utilisateur dans l'ORDER BY

        sql = f"""
        WITH q AS (
            SELECT websearch_to_tsquery('docuscan_fr', :q) AS qfr, websearch_to_tsquery('docuscan_en', :q) AS qen
        ), hits AS (
            SELECT p.id AS page_id, p.document_id, p.page_number, d.filename, d.created_at, d.folder, d.mime_type,
                   (ts_rank_cd(p.search_vector, q.qfr) + ts_rank_cd(p.search_vector, q.qen)
                    + CASE WHEN strpos(lower(unaccent(d.filename)), lower(unaccent(:q))) > 0 THEN 0.1 ELSE 0 END
                   ) AS score,
                   count(*) OVER () AS total
            FROM page_texts p JOIN documents d ON d.id = p.document_id, q
            WHERE {" AND ".join(where)}
            ORDER BY {order}
            LIMIT :limit OFFSET :offset
        )
        SELECT h.*, CASE WHEN p.search_vector @@ q.qfr
                         THEN ts_headline('docuscan_fr', p.extracted_text, q.qfr, :hl)
                         ELSE ts_headline('docuscan_en', p.extracted_text, q.qen, :hl) END AS snippet
        FROM hits h JOIN page_texts p ON p.id = h.page_id, q
        ORDER BY {order.replace("p.document_id", "h.document_id").replace("p.page_number", "h.page_number")
                  .replace("d.created_at", "h.created_at")}
        """
        rows = db.execute(text(sql), params).mappings().all()
        total = int(rows[0]["total"]) if rows else 0
        if not rows and page > 1:  # page hors limites : recompter pour une pagination cohérente
            count_sql = f"""
            WITH q AS (SELECT websearch_to_tsquery('docuscan_fr', :q) AS qfr,
                              websearch_to_tsquery('docuscan_en', :q) AS qen)
            SELECT count(*) FROM page_texts p JOIN documents d ON d.id = p.document_id, q
            WHERE {" AND ".join(where)}"""
            total = int(db.execute(text(count_sql), params).scalar() or 0)
        hits = [
            Hit(document_id=str(r["document_id"]), filename=r["filename"], page_number=r["page_number"],
                snippet=r["snippet"] or "", matched_terms=extract_terms(r["snippet"] or ""),
                score=round(float(r["score"]), 4), created_at=r["created_at"], folder=r["folder"],
                mime_type=r["mime_type"])
            for r in rows
        ]
        return SearchResult(total=total, hits=hits)


def highlight_page(db: Session, page_id: int, query: str) -> str | None:
    """Texte complet de la page avec marqueurs de surlignage (même logique de correspondance que la recherche)."""
    row = db.execute(
        text(
            """
            WITH q AS (SELECT websearch_to_tsquery('docuscan_fr', :q) AS qfr,
                              websearch_to_tsquery('docuscan_en', :q) AS qen)
            SELECT CASE WHEN p.search_vector @@ q.qfr
                        THEN ts_headline('docuscan_fr', p.extracted_text, q.qfr, :o)
                        WHEN p.search_vector @@ q.qen
                        THEN ts_headline('docuscan_en', p.extracted_text, q.qen, :o)
                        ELSE NULL END
            FROM page_texts p, q WHERE p.id = :pid
            """
        ),
        {"q": query, "pid": page_id,
         "o": f"StartSel={MARK_START}, StopSel={MARK_END}, HighlightAll=true"},
    ).scalar()
    return row
