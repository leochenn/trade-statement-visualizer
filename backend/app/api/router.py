from fastapi import APIRouter

from app.api import diagnostics, health, imports, securities


api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(imports.router)
api_router.include_router(securities.router)
api_router.include_router(diagnostics.router)
