"""
Create a local demo account (development only).

    python seed.py            # demo@amy.local / amy-demo-pass, workspace "Demo Company"

Tables are created with ``alembic upgrade head`` (or automatically when
DB_AUTO_CREATE=true). Refuses to run outside dev/test.
"""

import asyncio
import sys

from app.auth import service
from app.core.config import get_settings
from app.core.exceptions import AMYException
from app.db.session import create_all, dispose_engine
from app.repositories.workspace_store import WorkspaceStore

DEMO_EMAIL = "demo@amy.local"
DEMO_PASSWORD = "amy-demo-pass"  # local demo only, never used outside dev/test


async def main() -> int:
    settings = get_settings()
    if not settings.is_local_env:
        print("seed.py only runs with APP_ENV=dev or test.", file=sys.stderr)
        return 2
    await create_all()
    try:
        try:
            user = await service.create_user(DEMO_EMAIL, DEMO_PASSWORD, "Demo User")
        except AMYException:
            print(f"Demo user already exists: {DEMO_EMAIL}")
            return 0
        workspace = await service.create_workspace(user, "Demo Company")
        await WorkspaceStore(workspace["id"]).update_company_profile(
            company_name="Demo Company",
            industry="B2B software",
            description="A demo company used to try AMY locally.",
            target_audience=["Operations leaders", "Founders"],
            brand_voice="Clear, practical and friendly",
            content_pillars=["Automation", "Productivity"],
            preferred_hashtags=["#Automation", "#Productivity"],
        )
        await service.set_onboarding_completed(workspace["id"])
        print(f"Created {DEMO_EMAIL} / {DEMO_PASSWORD} with workspace 'Demo Company'.")
        return 0
    finally:
        await dispose_engine()


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
