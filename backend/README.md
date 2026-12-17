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
      -> ResearchHypothesis

ResearchQuestion
  -> ResearchClaim
    -> ResearchClaimEvidence
      -> ResearchEvidence
```

A programme groups projects. A project holds the questions under investigation. A question may have several competing hypotheses. A hypothesis slug is unique within its question.

A claim is an auditable proposition attached to a question. It may also point at a hypothesis, but it does not have to. Claim status (`proposed`, `supported`, `challenged`, `mixed`, `unresolved`, `rejected`) is a recorded assessment. Adding an evidence link does not change it. A claim can stay `unresolved` no matter how many links it has.

Evidence is a separate record with a globally unique slug. Registering it does not make it reliable. Provenance is a JSON object that may record source identity, source URL or reference, collection method, collection timestamp, responsible actor, and a version or checksum. Empty provenance means those facts were not recorded. ANIMA does not invent them.

`ResearchClaimEvidence` connects one claim to one evidence record with a relation: `supports`, `challenges`, or `contextualizes`. The same evidence may support one claim and challenge another. The triple of claim, evidence, and relation is unique. Contradictory links stay in the register. There is no popularity score, vote, or automatic truth score.

A hypothesis is a proposition under consideration. It is not evidence, and it is not a claim that has been verified. Registering a hypothesis does not mean it has been accepted. Contradictory hypotheses stay side by side. Nothing ranks them by popularity or votes.

`status` on a hypothesis is a workflow state: `draft`, `proposed`, `under_review`, or `archived`. It does not say whether the proposition is true or false. Later evidence may support, challenge, or contextualize a hypothesis without automatically changing that status. ANIMA does not compute a truth score.

The initial PROJECT SENTIENCE question is registered without hypotheses. An empty hypothesis list is a valid laboratory state.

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
| GET | `/api/v1/questions/{question_id}/hypotheses` | List hypotheses for a question |
| GET | `/api/v1/hypotheses` | List hypotheses |
| GET | `/api/v1/hypotheses/{hypothesis_id}` | Read one hypothesis |
| GET | `/api/v1/claims` | List claims |
| GET | `/api/v1/claims/{claim_id}` | Read one claim |
| GET | `/api/v1/questions/{question_id}/claims` | List claims for a question |
| GET | `/api/v1/claims/{claim_id}/evidence` | List evidence linked to a claim |
| GET | `/api/v1/evidence` | List evidence |
| GET | `/api/v1/evidence/{evidence_id}` | Read one evidence record |
| GET | `/api/v1/evidence/{evidence_id}/claims` | List claims linked to evidence |

`GET /api/v1/questions` accepts optional `project_id` and `status` query parameters.

`GET /api/v1/projects/{project_id}/questions` accepts an optional `status` query parameter. An unknown project returns 404. A project with no matching questions returns an empty list.

`GET /api/v1/hypotheses` accepts optional `question_id` and `status` query parameters. `status` filters workflow state only.

`GET /api/v1/questions/{question_id}/hypotheses` accepts an optional `status` query parameter. An unknown question returns 404. A question with no hypotheses returns an empty list.

`GET /api/v1/claims` accepts optional `question_id`, `hypothesis_id`, `status`, `limit` (1–100), and `offset`. `GET /api/v1/questions/{question_id}/claims` accepts `status`, `limit`, and `offset`. An unknown question returns 404.

`GET /api/v1/evidence` accepts optional `evidence_type`, `limit`, and `offset`.

`GET /api/v1/claims/{claim_id}/evidence` and `GET /api/v1/evidence/{evidence_id}/claims` accept optional `relation`, `limit`, and `offset`. An unknown claim or evidence record returns 404.

Interactive schemas are served at `/docs`.
