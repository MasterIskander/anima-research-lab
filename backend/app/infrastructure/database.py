import psycopg

from app.core.config import settings


def database_is_ready() -> bool:
    url = settings.database_url.replace(
        "postgresql+psycopg://",
        "postgresql://",
        1,
    )

    try:
        with psycopg.connect(url, connect_timeout=2) as connection:
            connection.execute("SELECT 1")
        return True
    except psycopg.Error:
        return False