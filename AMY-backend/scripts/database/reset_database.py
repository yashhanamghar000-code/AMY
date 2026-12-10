"""
DESTRUCTIVE: drops and recreates every AMY table.

Run from AMY-backend/:
    python -m scripts.database.reset_database --confirm-destroy-all-data

Refuses to run when APP_ENV is stage/staging/prod/production.
"""

import argparse
import asyncio
import sys

import app.db.models  # noqa: F401  (registers every table on Base.metadata)
from app.core.config import get_settings
from app.db.base import Base
from app.db.session import dispose_engine, get_engine

PROTECTED_ENVS = {"stage", "staging", "prod", "production"}


async def reset_database() -> None:
    async with get_engine().begin() as connection:
        await connection.run_sync(Base.metadata.drop_all)
        await connection.run_sync(Base.metadata.create_all)
    await dispose_engine()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--confirm-destroy-all-data",
        action="store_true",
        help="required: acknowledges that all data will be deleted",
    )
    args = parser.parse_args()

    if get_settings().app_env.lower() in PROTECTED_ENVS:
        print("Refusing to reset a stage/production database.", file=sys.stderr)
        return 2

    if not args.confirm_destroy_all_data:
        print("Pass --confirm-destroy-all-data to really reset the database.")
        return 1

    asyncio.run(reset_database())
    print("Database reset complete.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
