# ANIMA backend

## Migrations

Schema changes go through Alembic. The API does not create tables at startup.

From `backend`, with the virtual environment active:

```bash
alembic upgrade head
alembic current
alembic history
alembic heads
```

`alembic current` shows the revision applied to the configured database. `alembic history` lists the migration chain. `alembic heads` shows the latest revision in the repository.

The Docker backend runs `alembic upgrade head` before Uvicorn starts. That command only moves forward. It does not downgrade or delete data.

PostgreSQL data lives in the Compose volume `anima_postgres_data`. Rebuilding images does not remove that volume.

To inspect the running stack:

```bash
docker compose exec backend alembic current
docker compose exec backend alembic history
```

Do not run `alembic downgrade` against the development database unless you intend to drop registry tables.
