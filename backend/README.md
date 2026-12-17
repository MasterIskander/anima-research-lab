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

## Research structure

```text
ResearchProgramme
  -> ResearchProject
    -> ResearchQuestion
```

A programme groups projects. A project holds the questions under investigation. A question slug is unique within its project, so two projects may use the same slug.

Questions do not store findings, evidence, or hypotheses. Those records are not part of this revision.

## Registry API

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/v1/programmes` | List programmes |
| GET | `/api/v1/programmes/{programme_id}` | Read one programme |
| GET | `/api/v1/projects` | List projects |
| GET | `/api/v1/projects/{project_id}` | Read one project |
| GET | `/api/v1/projects/{project_id}/questions` | List questions for a project |
| GET | `/api/v1/questions` | List questions |
| GET | `/api/v1/questions/{question_id}` | Read one question |

`GET /api/v1/questions` accepts optional `project_id` and `status` query parameters.

`GET /api/v1/projects/{project_id}/questions` accepts an optional `status` query parameter. An unknown project returns 404. A project with no matching questions returns an empty list.

Interactive schemas are served at `/docs`.
