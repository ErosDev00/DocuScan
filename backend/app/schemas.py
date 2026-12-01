"""Schémas Pydantic des requêtes et réponses de l'API."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, EmailStr, Field


class ErrorInfo(BaseModel):
    code: str
    message: str


class UserOut(BaseModel):
    id: int
    email: str
    role: str
    is_active: bool
    quota_mb: int | None = None
    created_at: datetime
    last_login_at: datetime | None = None


class LoginIn(BaseModel):
    email: str = Field(max_length=320)
    password: str = Field(max_length=256)


class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(max_length=256)


class SessionOut(BaseModel):
    user: UserOut
    csrf_token: str


class DocumentOut(BaseModel):
    id: uuid.UUID
    filename: str
    mime_type: str
    size_bytes: int
    sha256: str
    status: Literal["pending", "processing", "completed", "failed"]
    language: str
    folder: str | None
    page_count: int | None
    pages_done: int
    warnings: int = 0
    error: ErrorInfo | None = None
    created_at: datetime
    updated_at: datetime


class DocumentList(BaseModel):
    items: list[DocumentOut]
    total: int
    page: int
    size: int
    pages: int


class DocumentPatch(BaseModel):
    folder: str | None = Field(default=None, max_length=200)
    filename: str | None = Field(default=None, max_length=255)


class ReprocessIn(BaseModel):
    force_ocr: bool = False
    language: str | None = Field(default=None, max_length=32)


class StatusOut(BaseModel):
    document_id: uuid.UUID
    status: str
    job_id: int | None
    attempts: int
    progress: dict
    warnings: int
    error: ErrorInfo | None
    started_at: datetime | None
    finished_at: datetime | None


class PageMeta(BaseModel):
    page_number: int
    method: str
    ocr_confidence: float | None
    warning: ErrorInfo | None
    characters: int


class PageOut(BaseModel):
    document_id: uuid.UUID
    page_number: int
    page_count: int | None
    text: str
    highlighted: str | None = None
    method: str
    ocr_confidence: float | None
    warning: ErrorInfo | None


class SearchHit(BaseModel):
    document_id: uuid.UUID
    filename: str
    page_number: int
    snippet: str
    matched_terms: list[str]
    score: float
    created_at: datetime
    folder: str | None
    mime_type: str
    url: str


class SearchOut(BaseModel):
    query: str
    total: int
    page: int
    size: int
    pages: int
    took_ms: int
    items: list[SearchHit]


class SettingsOut(BaseModel):
    max_upload_mb: int
    max_pages: int
    user_quota_mb: int
    retention_days: int
    ocr_languages: list[str]
    default_ocr_language: str


class SettingsPatch(BaseModel):
    max_upload_mb: int | None = None
    max_pages: int | None = None
    user_quota_mb: int | None = None
    retention_days: int | None = None
    ocr_languages: list[str] | None = None
    default_ocr_language: str | None = None


class AdminUserPatch(BaseModel):
    is_active: bool | None = None
    role: Literal["user", "admin"] | None = None
    quota_mb: int | None = Field(default=None, ge=1, le=100_000)
    clear_quota: bool = False
