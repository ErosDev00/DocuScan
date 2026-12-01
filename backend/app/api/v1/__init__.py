from fastapi import APIRouter

from app.api.v1 import admin, auth, documents, meta, search

api_router = APIRouter(prefix="/api/v1")
for module in (auth, documents, search, admin, meta):
    api_router.include_router(module.router)
