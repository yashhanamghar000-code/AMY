"""DATABASE_URL handling: a blank value (as in .env.example) falls back to SQLite."""

import pytest

from app.core.config import DEFAULT_DATABASE_URL, Settings


@pytest.mark.parametrize("blank", ["", "   "])
def test_blank_database_url_uses_sqlite_default(blank):
    settings = Settings(_env_file=None, database_url=blank)
    assert settings.database_url == DEFAULT_DATABASE_URL
    assert settings.database_url.startswith("sqlite+aiosqlite:///")


def test_plain_postgres_url_gets_async_driver():
    settings = Settings(_env_file=None, database_url="postgresql://u:p@localhost:5432/db")
    assert settings.database_url == "postgresql+psycopg://u:p@localhost:5432/db"
