# ANIMA Architecture

## 1. Architectural style

ANIMA starts as a modular monolith: one backend codebase, one relational database, a separate frontend, and a worker process using the same backend package when asynchronous execution is introduced.

Microservices are explicitly out of scope until a measured scaling, isolation, or deployment requirement justifies them.

## 2. Components

### Web application
Research workspace, project management, run monitoring, evidence and claim inspection, and report presentation.

### API
Authentication boundary, authorization, validation, commands, and queries.

### Domain layer
Research entities, invariants, and state-transition rules.

### Application layer
Use cases, orchestration, and transaction boundaries.

### Provider layer
Normalized model-provider interface. MockProvider is the initial implementation.

### Persistence
PostgreSQL, SQLAlchemy 2.x, and Alembic migrations.

### Worker
Executes bounded research runs outside the HTTP request lifecycle.

### Event stream
Server-Sent Events for public-safe progress notifications.

## 3. Technology choices

| Area | Technology |
|---|---|
| Frontend | Next.js App Router |
| UI | React, TypeScript strict |
| Styling | Tailwind CSS |
| Backend | Python 3.12+, FastAPI |
| Validation | Pydantic v2 |
| ORM | SQLAlchemy 2.x |
| Migrations | Alembic |
| Database | PostgreSQL |
| Workflow | Explicit application-level state machine |
| Live updates | SSE |
| Local infrastructure | Docker Compose |

pgvector, Redis, Celery, Kubernetes, and microservices are deferred.

LangGraph may be evaluated later behind an adapter if workflow complexity demonstrates a concrete need.

## 4. Research run lifecycle

Initial lifecycle:

```text
CREATED
  -> PLAN_PROPOSED
  -> PLAN_APPROVED
  -> RUNNING
  -> CRITIQUE
  -> SYNTHESIS
  -> REVIEW_REQUIRED
  -> COMPLETED
```

Terminal alternatives:

```text
FAILED
CANCELLED
BUDGET_EXHAUSTED
```

Every transition must be validated and recorded as an event.

The persistent machine, its row lock, and its read API are described in section 9. This stage does not execute tasks or call a model provider.

Execution must have explicit limits for tasks, retries, runtime, and provider cost.

Human approval is required before publication and externally consequential actions.

## 5. Provider abstraction

Domain and application code must not depend directly on a vendor SDK.

A provider adapter accepts a normalized request and returns a validated normalized result.

Initial implementation: deterministic MockProvider.

Real providers are optional adapters with timeouts, retry limits, error normalization, and budget controls.

## 6. API conventions

REST handles commands and queries.

Initial route families:

- `/api/v1/programmes`
- `/api/v1/projects`
- `/api/v1/questions`
- `/api/v1/hypotheses`
- `/api/v1/claims`
- `/api/v1/evidence`
- `/api/v1/events`
- `/api/v1/runs`
- `/api/v1/runs/{id}/events`
- `/api/v1/reports`

Research records form this chain:

```text
ResearchProgramme → ResearchProject → ResearchQuestion → ResearchHypothesis
```

A question may also hold claims. Claims connect to evidence through an explicit relation:

```text
ResearchQuestion → ResearchClaim → ResearchClaimEvidence → ResearchEvidence
```

A claim may point at a hypothesis, but it does not have to. The relation is `supports`, `challenges`, or `contextualizes`. One evidence record may support one claim and challenge another. Adding a link does not change claim status. Hypothesis status remains a workflow marker and is not a scientific verdict. Claim status is a recorded assessment, not a score computed from evidence. Provenance stays on the evidence record. Empty provenance means the source facts were not recorded.

SSE is used for one-way run progress. Persisted research events remain the source of truth. A notification stream is not the ledger and is not part of the current ledger implementation.

## 7. Repository layout

```text
backend/
  app/
    api/
    application/
    domain/
    infrastructure/
    providers/
    main.py
  tests/

frontend/
  app/
  components/
  lib/

docs/
specs/
```

## 8. Research Event Ledger

The ledger is the append-only domain record of research activity. It is not an application log, a chat transcript, or a notification stream.

`research_events` stores a stable UUID, an event type, a payload schema version, `occurred_at`, `recorded_at`, an actor, a polymorphic subject, optional correlation and causation identifiers, and a JSON object payload. `occurred_at` is the claimed time of the event and is supplied by the recorder. `recorded_at` is the time PostgreSQL stores the row. ANIMA does not invent either timestamp, and it does not invent an actor.

Event types are strings in the form `domain.entity.action`, for example `research.claim.registered`. They are not a PostgreSQL enum, so a new type does not need a migration. Actor category is controlled: `human`, `agent`, `system`, or `external`.

The subject is polymorphic. `subject_type` names the kind of research object, and `subject_id` may name its UUID. There is no foreign key from `subject_id` to programmes, projects, questions, hypotheses, claims, evidence, or future runs. That keeps one ledger able to refer to all of them. `causation_id` does reference another event, and deletion of the cause is restricted. The check `causation_id IS DISTINCT FROM id` rejects an event that names itself as its cause. A null cause remains valid.

Application code can append a validated event. It exposes no update and no delete. PostgreSQL triggers reject `UPDATE` and `DELETE` at runtime. A migration downgrade may drop the table; that rollback is not a runtime edit. The public API is read-only: `GET /api/v1/events/count`, `GET /api/v1/events`, `GET /api/v1/events/{event_id}`, and `GET /api/v1/events/{event_id}/caused-events`. The count route returns `{"count": N}` from SQL `COUNT(*)` and accepts the same filters as the list, without `limit` or `offset`. Lists accept bounded `limit` and `offset` and are ordered by `recorded_at` descending, then `id` ascending. `since` and `until` filter `occurred_at` inclusively. The Observatory total comes from the count route. The length of a page is not a total.

The payload is a JSON object. It may carry operation metadata, identifiers, a short description, references, assumptions, a sanitized result, or reproducibility data. It must not carry hidden chain-of-thought, private system prompts, credentials, raw private user data, or unrestricted execution instructions. Key names are normalized by lowercasing them and removing characters that are not letters or digits. A key is rejected when that normalized name contains a forbidden token such as `apikey`, `password`, `secret`, `credential`, `systemprompt`, `chainofthought`, or `internalreasoning`. The same rule redacts keys before the Observatory displays a payload. The check walks nested objects and arrays. It does not read string values. This is key-name filtering, not content inspection or a data-loss-prevention system. An empty object means no extra structured information was available. The service does not replace it with a guess.

Migration `0005_research_event_ledger` does not backfill events for records that already exist. An empty ledger is the correct state after installation.

Registry changes are not recorded automatically. A research-run transition appends its own event in the same database transaction as the status change. Agents and provider calls are not part of this ledger yet.

Future Server-Sent Events may announce that a new event was recorded. Those notifications are not the audit record.

## 9. Research runs

A research run is one registered attempt to investigate a research question. Its status is a workflow state. It is not evidence, and it is not a verdict on the question.

The allowed forward path is `created` → `plan_proposed` → `plan_approved` → `running` → `critique` → `synthesis` → `review_required` → `completed`. Any non-terminal state may move to `failed` or `cancelled`. Only `running` may move to `budget_exhausted`. `completed`, `failed`, `cancelled`, and `budget_exhausted` are terminal. `completed` means the procedure finished. It does not establish that a hypothesis or claim is true.

Completion requires a human reviewer with an id and one review decision: `approved`, `rejected`, or `inconclusive`. That decision is about the run's output. It does not alter hypotheses, claims, or evidence. The completion event records the two statuses, the decision, and the reviewer id. It does not copy the plan.

The transition service checks the current row with `SELECT FOR UPDATE`, validates the requested step, updates the run, and appends a research event. It does not commit. The caller owns the transaction, so a rollback removes both the status change and the event. There is no public route that mutates a run.

`started_at` is the caller-supplied time of the transition into `running`. `completed_at` is the caller-supplied time of the transition into a terminal state. Missing times are not filled in by the clock.

Migration `0007_research_runs` creates the table empty.

Read routes:

- `GET /api/v1/runs`
- `GET /api/v1/runs/{run_id}`
- `GET /api/v1/questions/{question_id}/runs`
- `GET /api/v1/runs/{run_id}/events`

## 10. Security boundaries

All user input, retrieved documents, external sources, and model outputs are untrusted.

Foundation must not execute arbitrary model-generated code or shell commands.

Public-safe events must be filtered before delivery. Private prompts, credentials, personal data, and hidden reasoning are never public observatory content.

## 11. Deployment

Development is local-first and environment-driven.

Production deployment, authentication hardening, backups, monitoring, tenant isolation, and external agent registration require separate implementation and review.