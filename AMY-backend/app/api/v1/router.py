"""Aggregates every v1 endpoint router."""

from fastapi import APIRouter

from app.api.v1.endpoints import (
    agents,
    amy,
    analytics,
    assets,
    auth,
    billing,
    calendar,
    competitors,
    content,
    creative,
    health,
    invitations,
    keywords,
    linkedin,
    memory,
    models,
    notifications,
    recurring,
    research,
    settings,
    tasks,
    voice,
    workspaces,
)

api_router = APIRouter()

for module in (
    health,
    auth,
    workspaces,
    invitations,
    billing,
    agents,
    tasks,
    amy,
    research,
    competitors,
    keywords,
    content,
    creative,
    models,
    assets,
    linkedin,
    calendar,
    recurring,
    notifications,
    analytics,
    memory,
    settings,
    voice,
):
    api_router.include_router(module.router)
