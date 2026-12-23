import os
from collections.abc import Iterator
from pathlib import Path

import psycopg
import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker

from app.api.dependencies import get_session, get_session_factory
from app.core.config import settings
from app.main import app


BACKEND_ROOT = Path(__file__).resolve().parents[1]
TEST_DATABASE_NAME = "anima_test"


def _test_database_url() -> str:
    parsed = make_url(settings.database_url)
    if parsed.database == TEST_DATABASE_NAME:
        return parsed.render_as_string(hide_password=False)
    if parsed.database != "anima":
        raise RuntimeError(
            "Refusing to derive a test database from "
            f"{parsed.database!r}. Expected the development database name anima."
        )
    return parsed.set(database=TEST_DATABASE_NAME).render_as_string(hide_password=False)


def _admin_dsn(database_url: str) -> str:
    admin = make_url(database_url).set(drivername="postgresql", database="postgres")
    return admin.render_as_string(hide_password=False)


def _recreate_test_database(database_url: str) -> None:
    parsed = make_url(database_url)
    if parsed.database != TEST_DATABASE_NAME:
        raise RuntimeError("Refusing to recreate a database that is not anima_test.")

    with psycopg.connect(_admin_dsn(database_url), autocommit=True) as connection:
        connection.execute(
            """
            SELECT pg_terminate_backend(pid)
            FROM pg_stat_activity
            WHERE datname = 'anima_test' AND pid <> pg_backend_pid()
            """
        )
        connection.execute("DROP DATABASE IF EXISTS anima_test")
        connection.execute("CREATE DATABASE anima_test")


@pytest.fixture(scope="session")
def migrated_database() -> Iterator[str]:
    database_url = _test_database_url()
    _recreate_test_database(database_url)

    previous = os.environ.get("ALEMBIC_DATABASE_URL")
    os.environ["ALEMBIC_DATABASE_URL"] = database_url
    config = Config(str(BACKEND_ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_ROOT / "alembic"))
    command.upgrade(config, "head")
    command.upgrade(config, "head")

    yield database_url

    if previous is None:
        os.environ.pop("ALEMBIC_DATABASE_URL", None)
    else:
        os.environ["ALEMBIC_DATABASE_URL"] = previous


@pytest.fixture
def session(migrated_database: str) -> Iterator[Session]:
    engine = create_engine(migrated_database, pool_pre_ping=True)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    db_session = factory()
    try:
        yield db_session
    finally:
        db_session.close()
        engine.dispose()


@pytest.fixture
def client(migrated_database: str) -> Iterator[TestClient]:
    engine = create_engine(migrated_database, pool_pre_ping=True)
    factory = sessionmaker(bind=engine, expire_on_commit=False)

    def override_session() -> Iterator[Session]:
        db_session = factory()
        try:
            yield db_session
        finally:
            db_session.close()

    app.dependency_overrides[get_session] = override_session
    app.dependency_overrides[get_session_factory] = lambda: factory
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()
        engine.dispose()
