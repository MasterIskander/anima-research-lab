$ErrorActionPreference = "Stop"

$files = @{}

$files["backend/pyproject.toml"] = @'
[build-system]
requires = ["setuptools>=75"]
build-backend = "setuptools.build_meta"

[project]
name = "anima-backend"
version = "0.1.0"
description = "ANIMA Open AI Research Laboratory backend"
requires-python = ">=3.12"
dependencies = [
    "fastapi>=0.115,<1.0",
    "uvicorn[standard]>=0.34,<1.0",
    "pydantic-settings>=2.7,<3.0",
    "psycopg[binary]>=3.2,<4.0",
]

[project.optional-dependencies]
dev = [
    "pytest>=8.3,<9.0",
    "httpx>=0.28,<1.0",
]

[tool.setuptools.packages.find]
include = ["app*"]

[tool.pytest.ini_options]
testpaths = ["tests"]
pythonpath = ["."]
addopts = "-ra"
'@

$files["backend/app/__init__.py"] = ""
$files["backend/app/api/__init__.py"] = ""
$files["backend/app/api/routes/__init__.py"] = ""
$files["backend/app/core/__init__.py"] = ""
$files["backend/app/infrastructure/__init__.py"] = ""

$files["backend/app/core/config.py"] = @'
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


PROJECT_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "ANIMA"
    app_environment: str = "development"
    log_level: str = "INFO"

    database_url: str = (
        "postgresql+psycopg://anima:change-me-local-only"
        "@localhost:5432/anima"
    )


settings = Settings()
'@

$files["backend/app/core/logging.py"] = @'
import json
import logging
from datetime import datetime, timezone


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }

        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)

        return json.dumps(payload, ensure_ascii=False)


def configure_logging(level: str = "INFO") -> None:
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())

    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(level.upper())
'@

$files["backend/app/infrastructure/database.py"] = @'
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
'@

$files["backend/app/api/routes/health.py"] = @'
from fastapi import APIRouter, HTTPException, status

from app.core.config import settings
from app.infrastructure.database import database_is_ready


router = APIRouter(tags=["health"])


@router.get("/health")
def health() -> dict[str, str]:
    return {
        "status": "ok",
        "application": settings.app_name,
    }


@router.get("/ready")
def readiness() -> dict[str, str]:
    if not database_is_ready():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database is unavailable",
        )

    return {
        "status": "ready",
        "database": "connected",
    }
'@

$files["backend/app/main.py"] = @'
from fastapi import FastAPI

from app.api.routes.health import router as health_router
from app.core.config import settings
from app.core.logging import configure_logging


configure_logging(settings.log_level)

app = FastAPI(
    title="ANIMA API",
    description="Open AI Research Laboratory",
    version="0.1.0",
)

app.include_router(health_router)
'@

$files["backend/tests/test_health.py"] = @'
from fastapi.testclient import TestClient

from app.main import app
from app.api.routes import health


client = TestClient(app)


def test_health_returns_ok():
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert response.json()["application"] == "ANIMA"


def test_readiness_returns_ready(monkeypatch):
    monkeypatch.setattr(health, "database_is_ready", lambda: True)

    response = client.get("/ready")

    assert response.status_code == 200
    assert response.json()["status"] == "ready"


def test_readiness_returns_503_when_database_unavailable(monkeypatch):
    monkeypatch.setattr(health, "database_is_ready", lambda: False)

    response = client.get("/ready")

    assert response.status_code == 503
'@

foreach ($entry in $files.GetEnumerator()) {
    $path = Join-Path (Get-Location) $entry.Key
    $directory = Split-Path $path -Parent

    New-Item -ItemType Directory -Force -Path $directory | Out-Null

    $content = $entry.Value
    $content = $content -replace '^\r?\n', ''

    [System.IO.File]::WriteAllText(
        $path,
        $content,
        [System.Text.UTF8Encoding]::new($false)
    )

    Write-Host "created $($entry.Key)" -ForegroundColor Green
}

Write-Host "`nBackend skeleton created." -ForegroundColor Cyan