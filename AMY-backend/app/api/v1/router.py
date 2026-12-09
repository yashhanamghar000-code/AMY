"""Aggregates every v1 endpoint router."""

from fastapi import APIRouter

from app.api.v1.endpoints import (
    agents,
    amy,
    analytics,
    calendar,
    competitors,
    content,
    creative,
    health,
    keywords,
    linkedin,
    memory,
    research,
    settings,
    tasks,
    voice,
)

api_router = APIRouter()

for module in (
    health,
    agents,
    tasks,
    amy,
    research,
    competitors,
    keywords,
    content,
    creative,
    linkedin,
    calendar,
    analytics,
    memory,
    settings,
    voice,
):
    api_router.include_router(module.router)
