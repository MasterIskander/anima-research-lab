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

SSE is used for one-way run progress. Persisted events remain the source of truth; SSE is a delivery mechanism, not the audit log.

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

Research events are append-only records describing meaningful state changes and outputs.

Each event should identify:

- event ID and timestamp;
- research run and optional task;
- actor or agent role;
- event type;
- schema version;
- sanitized structured payload.

The ledger must preserve provenance without storing hidden chain-of-thought, secrets, or unnecessary personal data.

## 9. Security boundaries

All user input, retrieved documents, external sources, and model outputs are untrusted.

Foundation must not execute arbitrary model-generated code or shell commands.

Public-safe events must be filtered before delivery. Private prompts, credentials, personal data, and hidden reasoning are never public observatory content.

## 10. Deployment

Development is local-first and environment-driven.

Production deployment, authentication hardening, backups, monitoring, tenant isolation, and external agent registration require separate implementation and review.