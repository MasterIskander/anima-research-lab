# Foundation v0.1 — Implementation Plan

## Goal

Deliver a locally runnable ANIMA application and one end-to-end deterministic research run using MockProvider.

## FND-001 — Repository foundation

- Documentation and repository structure.
- `.gitignore` and `.env.example`.
- Docker Compose with PostgreSQL.
- Initial architecture decisions.

**Acceptance:** clean repository, no secrets tracked, database starts and becomes healthy.

## FND-002 — Backend skeleton

- Python project configuration.
- FastAPI application.
- `/health` and `/ready` endpoints.
- Environment-based settings.
- Structured logging and pytest setup.

**Acceptance:** API starts locally and health checks pass.

## FND-003 — Frontend skeleton

- Next.js App Router.
- TypeScript strict.
- Tailwind CSS.
- Minimal ANIMA workspace shell.

**Acceptance:** frontend starts and displays application identity and API connectivity.

## FND-004 — Persistence foundation

- SQLAlchemy configuration.
- Alembic setup.
- Initial Programme, Project, Question, and ResearchRun entities.
- Repository tests.

**Acceptance:** migrations apply cleanly and basic persistence tests pass.

## FND-005 — Provider contract

- Normalized provider interface.
- Deterministic MockProvider.
- Validated structured output.
- Timeout and error behavior.

**Acceptance:** offline tests do not require external model access.

## FND-006 — Research runtime

- Explicit run state machine.
- Task contracts.
- Task/retry/runtime limits.
- Cancellation and failure handling.
- Persisted ResearchEvent records.

**Acceptance:** legal and illegal transitions are tested.

## FND-007 — Multi-role demonstration

Implement Coordinator, Explorer, Analyst, Critic, and Synthesizer using MockProvider.

**Acceptance:** a complete deterministic run produces persisted structured results.

## FND-008 — Research observatory

- Project and run overview.
- Task status.
- Event history.
- Claims and evidence references.
- Safe progress updates via SSE.

**Acceptance:** a user can inspect a run without reading private internal prompts or hidden reasoning.

## FND-009 — Report generation

- Versioned report.
- Claims and evidence references.
- Uncertainties and limitations.
- Human review status.

**Acceptance:** report can be reconstructed from persisted run data.

## FND-010 — End-to-end verification

A clean checkout can:

1. Start PostgreSQL.
2. Start the API and frontend.
3. Apply migrations.
4. Create a research project.
5. Execute a MockProvider run.
6. Inspect events and task outputs.
7. View a generated report.

All steps must work without paid model APIs.

## Delivery rules

Each task must include implementation, tests, documentation, and a concise change report.

Do not start parallel implementation of shared contracts or migrations without assigning explicit ownership.