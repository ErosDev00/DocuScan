from __future__ import annotations

import math
import time
from datetime import datetime
from typing import Literal
from urllib.parse import quote

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.deps import current_user
from app.core.errors import AppError
from app.core.ratelimit import check_rate
from app.db.models import User
from app.db.session import get_db
from app.schemas import SearchHit, SearchOut
from app.search.service import PostgresFullTextSearch, SearchBackend, SearchFilters

router = APIRouter(tags=["search"])
backend: SearchBackend = PostgresFullTextSearch()


@router.get("/search", response_model=SearchOut)
def search(
    request: Request,
    q: str = Query(""),
    sort: Literal["relevance", "date"] = "relevance",
    type: Literal["pdf", "image"] | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    folder: str | None = Query(None, max_length=80),
    document_id: str | None = Query(None, max_length=36),
    page: int = Query(1, ge=1, le=10_000),
    size: int = Query(10, ge=1, le=50),
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    check_rate(request, "search", get_settings().rate_search, user_id=user.id)
    query = q.strip()
    if not query or len(query) > 200:
        raise AppError(400, "INVALID_QUERY")
    started = time.perf_counter()
    result = backend.search(
        db, owner_id=user.id, query=query, sort=sort, page=page, size=size,
        filters=SearchFilters(doc_type=type, date_from=date_from, date_to=date_to, folder=folder,
                              document_id=document_id),
    )
    items = [
        SearchHit(
            document_id=h.document_id, filename=h.filename, page_number=h.page_number, snippet=h.snippet,
            matched_terms=h.matched_terms, score=h.score, created_at=h.created_at, folder=h.folder,
            mime_type=h.mime_type, url=f"/documents/{h.document_id}?page={h.page_number}&q={quote(query)}",
        )
        for h in result.hits
    ]
    return SearchOut(query=query, total=result.total, page=page, size=size,
                     pages=max(1, math.ceil(result.total / size)), took_ms=int((time.perf_counter() - started) * 1000),
                     items=items)
